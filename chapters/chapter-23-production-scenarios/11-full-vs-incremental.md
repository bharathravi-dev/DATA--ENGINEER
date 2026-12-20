# 11: Full Load vs Incremental Load: When to Use Each

> Incremental loads are cheaper, and they silently drift if the change-tracking is weak. The question checks whether you know exactly what each method misses.

**Lab:** [project/labs/lab_10_full_vs_incremental.py](project/labs/lab_10_full_vs_incremental.py) · output [results/labs/lab_10_full_vs_incremental.txt](project/results/labs/lab_10_full_vs_incremental.txt)

---

## 1. The reproduction
A 100k-row customers table gets 500 inserts, 1,000 updates, 50 hard deletes and 20 updates by a script that forgot `updated_at`, every day for 7 days:
```
method                     rows read   rows wrong
full reload                  712,600            0
incremental (updated_at)      10,487          481
CDC (log-based)               10,990            0
```
The watermark load reads 68× fewer rows, and ends up with 350 deleted customers still present plus the missed silent updates.

## 2. The answer
| Method | Use when | Misses / cost |
|---|---|---|
| **Full load** | small tables (up to a few million rows), sources without reliable change tracking, periodic resets | reads everything every time; heavy on the source at scale |
| **Incremental by watermark** (`updated_at > last`, or `id > last` for append-only) | append-only facts; trustworthy `updated_at`; soft deletes in the source | hard deletes; rows updated without a new timestamp; clock skew and long transactions committing "in the past" |
| **CDC** (log-based) | large, frequently updated tables; deletes matter; history needed | more infrastructure (Ch 14, Ch 22 lesson 05) |
| **Hybrid** | daily incremental + weekly full reconcile/reload | catches drift at a known cadence |
Implementation details that matter in interviews:
- Use a watermark with an **overlap** (`updated_at > last - 10 minutes`) and MERGE, to survive clock skew and in-flight transactions; dedupe by key.
- Store the watermark in a control table written in the same transaction as the data (or derive it from the target: `max(updated_at)`).
- Detect deletes: soft-delete flags at the source, or compare key sets periodically (anti-join source keys vs target keys).
- Reconcile counts with the source daily, whatever the method.

## 3. Follow-ups
- *"The source has no updated_at at all."* Full loads for small tables; hash-compare rows (checksum per row) for medium ones; ask for CDC for large ones.
- *"Incremental from files?"* Auto Loader / file notifications track which files were processed (checkpointed); the same ideas apply.
- *"What about Delta as a source?"* Change Data Feed gives row-level inserts/updates/deletes between versions (Ch 7).

## Check yourself
1. What two kinds of change does an `updated_at` watermark miss?
2. Why add an overlap to the watermark?
3. When is a full load the right answer even for a big team?

---

**Next:** [12: The Dev → Prod Deployment Process](12-dev-to-prod-deployment.md)

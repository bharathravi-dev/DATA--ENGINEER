# 14: Exercises

Work in [project/](project/). ⭐ = core, ⭐⭐ = stretch. ✅ = checked solution in [solutions/solutions.py](project/solutions/solutions.py).

## Reruns, schemas, late data, backfills (lessons 02–05)
1. ⭐ In lab 01, make the append mode safe with Delta's `txnAppId`/`txnVersion` write options and show the retry adds nothing.
2. ✅ ⭐ Build an append guarded by a ledger of loaded batch ids, committed in the same transaction as the data.
3. ⭐ In lab 02, add a type change (`order_id` int → string) and extend the contract check to classify it.
4. Write the message you'd send the producer team about the rename in lab 02 (what broke, what you need, by when).
5. ✅ ⭐ Given an ingest log, return the event-date partitions to recompute, honouring a lateness policy.
6. ⭐⭐ In lab 03, add a `last_restated_at` column per gold partition and a view consumers can query for "what changed since yesterday".
7. ⭐ Estimate lab 04's backfill for 5 years of 50M orders/month from one month's timing. Show the arithmetic.
8. ✅ ⭐ Write a backfill planner: skip done chunks, newest first, bounded batch size.

## Performance and memory (lessons 06–07)
9. ⭐ In lab 05, add salting to the skewed join (10 salts) with AQE and broadcast off; compare rows per task.
10. ⭐ Find the skewed key in lab 05 using only the Spark UI (no code). Write down the clicks.
11. ⭐⭐ In lab 06, replace `collect_list` with a two-stage aggregation that still returns the 10 latest orders per restaurant.
12. Explain the difference between `spark.executor.memory` and `spark.executor.memoryOverhead` with a PySpark UDF example.

## Duplicates and small files (lessons 08–09)
13. ✅ ⭐ Write a function that returns how many output files a write should produce for a target file size.
14. ⭐ In lab 07, add a fourth cause: a source file loaded twice under two names. How do you recognise it? (Hint: `_metadata.file_path`, file size and row hashes.)
15. ⭐ In lab 08, turn on optimized writes / auto compaction properties if your Delta version supports them ⚠️ VERIFY, and compare file counts.

## Cost, loads, deployment (lessons 10–12)
16. ⭐ Change lab 09's prices (spot discount 40%, node-hour $0.8) and rerun the plan. Does the order of steps change?
17. ✅ ⭐ Write a per-day reconciliation check between a gold metric and its source with a tolerance, and show why a total-only check fails on lab 12's bug.
18. ⭐ In lab 10, add delete detection to the watermark method by comparing key sets weekly. How many wrong rows remain?
19. Write the deployment plan for changing the revenue definition in lab 12's gold table (expand/contract, backfill, reconciliation, switch, rollback).

## Mini project and interview practice (lesson 13)
20. ⭐ Hide a new bug in lab 12 and have someone else find it with the method.
21. ⭐ Answer each of the 12 scenarios out loud in 90 seconds using the five steps. Record one and review it.
22. ⭐⭐ Write a one-page on-call runbook for FoodRun's daily revenue pipeline: alerts, first checks, common fixes, who to tell.

---

**Next:** [15: Solutions](15-solutions.md)

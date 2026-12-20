# 16: Interview Questions: the 12 Scenarios as 60-Second Answers

Each answer follows clarify → contain → diagnose → fix → prevent. Practise saying them, then go deeper on whatever the interviewer picks.

1. **A pipeline failed halfway. How do you rerun it without duplicates?** Check whether writes are idempotent and whether consumers read partial data; pause downstream; use table history and the orchestrator to see what committed; rerun with partition overwrite or MERGE (clean up a non-idempotent append first); prevent by making every write idempotent and testing uniqueness after loads.
2. **The source added, removed or renamed a column.** Default schema enforcement rejects it; classify the change against the contract; accept additive nullable columns, hold removals/renames/type changes and confirm with the producer; map renames explicitly; prevent with data contracts, a schema registry and alerts on rejected loads.
3. **Data arrived 2 days late.** Find affected event dates from the late batch; restate only those partitions idempotently and downstream in order; tell consumers what changed; prevent with event/ingest dates on every row, a lateness policy, and late-data monitoring.
4. **Backfill 1 year.** Estimate from one chunk; chunk by partition with idempotent writes; track progress in a control table; isolate resources; verify counts and sums per chunk; switch consumers after verification.
5. **20 minutes → 2 hours.** Compare with a good run: input size, files, tasks, task-time distribution, spill, plan; skew (one long task) → AQE/broadcast/salting; small files → compaction; spill → more partitions; prevent with run metrics and regression alerts.
6. **Executor OOM.** Driver or executor, which stage and task; skewed key, giant per-key objects, oversized partitions, Python overhead; fix the cause (skew, aggregation, partitions) before adding memory; guardrails like maxResultSize.
7. **Duplicates in the target.** Group duplicates by audit columns to find the cause (retried append, join fan-out, redelivery); dedupe deterministically in one atomic write; prevent with idempotent writes, unique-key checks on dimensions, stream dedup, and uniqueness tests.
8. **Small files.** Measure numFiles/avg size; OPTIMIZE (+ clustering) and VACUUM after retention; fix writers (repartition to target size, auto compaction, longer triggers, low-cardinality partitions); monitor file stats.
9. **Reduce cost by 30%.** Tag and break down spend; low-risk wins first (idle clusters, unused jobs, storage tiers), then spot, right-sizing, schedule changes, incremental processing; budgets, policies and showback to keep it saved.
10. **Full vs incremental.** Full for small tables or weak change tracking; watermark for append-only or trustworthy updated_at (misses hard deletes and silent updates); CDC for big, changing tables; reconcile counts and do periodic full compares.
11. **Dev → prod.** Branch, PR review, CI tests, CD through dev/test with IaC, approval gate, same artifact to prod, smoke checks; expand/contract schemas and side-by-side versions for data changes; rollback by artifact or view switch.
12. **Wrong numbers on a dashboard.** Clarify metric/filter/comparison/since when; walk the layers with the same definition; find the change; fix, restate, verify vs source; incident note; add the missing test and a per-day reconciliation.

## Follow-ups to expect
- "What if you can't rerun because the source data is gone?" (Bronze/raw retention exists for this reason; otherwise restore from backups or time travel.)
- "How do you know it's fixed?" (Reconciliation vs source, not "the job passed".)
- "Who do you tell, and when?" (Consumers as soon as impact is known, again when fixed, with what changed.)
- "Tell me about a time this happened to you." (STAR, Ch 24; use a lab as a true small-scale story if you lack a work example, and say so.)

---

**Next:** [17: Practice Plan and Checklist](17-practice-plan-and-checklist.md)

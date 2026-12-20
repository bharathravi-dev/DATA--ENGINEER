# 17: Interview Questions

> Questions interviewers ask about an end-to-end project like this one. Answer with your own numbers. 🟢 basic · 🟡 intermediate · 🔴 advanced. Lesson in brackets.

## A. Design and sources (Q1–Q9)

**Q1 🟢 Walk me through your project's architecture.** *(01, 14)*
Sources (Postgres via Debezium CDC, app events, a REST API) → Kafka → Spark Structured Streaming into Delta bronze → silver via MERGE → dbt marts on a warehouse → quality gate → dashboard; Airflow runs it daily; alerts on failure. Then say one number and one trade-off.

**Q2 🟢 Why CDC instead of querying `updated_at`?** *(03)*
Log-based CDC sees deletes and every intermediate state, doesn't load the app's tables, and orders changes by LSN. `updated_at` polling misses deletes, misses rows when clocks or transactions overlap, and needs an index.

**Q3 🟡 What's in a Debezium message and which field orders changes?** *(03)*
`before`, `after`, `op` (r/c/u/d), `source` (db, table, txId, `lsn`), `ts_ms`. The LSN orders changes; `ts_ms` is processing time and Kafka offsets only order within a partition.

**Q4 🟡 What is a replication slot and what can go wrong?** *(03, 12)*
It tracks how far the consumer has read so Postgres keeps the WAL it still needs. If the consumer stops, WAL accumulates and can fill the disk; monitor slot lag, set `max_slot_wal_keep_size`, and alert.

**Q5 🟡 Why `REPLICA IDENTITY FULL`?** *(03)*
So update and delete events carry the full old row, not just the key. Useful for auditing and for deletes in downstream tables; costs more WAL.

**Q6 🟡 How do you ingest a paginated, rate-limited API reliably?** *(05)*
Token from a secret store, bounded time window, follow the cursor, retry 429/5xx with `Retry-After` or exponential backoff, fail fast on 4xx, watermark with an overlap, move the watermark only after the write, dedupe downstream.

**Q7 🟡 Why keep bronze raw and unparsed?** *(04)*
Parsing can fail or change; raw bronze lets you rebuild silver after any bug and audit exactly what arrived. Add offsets and ingest time for lineage.

**Q8 🔴 One Kafka topic per table or one for everything?** *(03, 04)*
Per table (Debezium's default): independent schemas, retention and consumers, ordering per key within a table. A single topic only makes sense for cross-table ordering (Debezium's transaction metadata or the outbox pattern).

**Q9 🔴 How would you guarantee ordering for one order's events?** *(03, 06)*
Key messages by primary key so one order's changes stay in one partition; in silver, order by LSN anyway and guard MERGEs with `source.lsn > target.lsn`, so even replays or re-snapshots can't go backwards.

## B. Processing and modeling (Q10–Q20)

**Q10 🟢 What does `trigger(availableNow=True)` do?** *(04)*
Processes everything available since the last checkpoint, possibly in several micro-batches, then stops. Streaming semantics with a batch schedule; switch to `processingTime` for continuous runs.

**Q11 🟡 How is your pipeline exactly-once?** *(04, 06)*
Bronze: checkpointed offsets + Delta's idempotent batch commits. Silver: `foreachBatch` can repeat, so the MERGE is idempotent (key match + LSN guard; insert-if-new for events). End to end it's effectively once.

**Q12 🟡 Explain your MERGE for CDC.** *(06)*
Parse, take the latest change per key by LSN, then MERGE: delete when op = d and newer; update when newer; insert when not matched and not a delete.

**Q13 🟡 How did you implement SCD2?** *(06)*
Staged MERGE: each change once with merge_key = id (closes the current row when the city changed) and once with merge_key = NULL (inserts the new version). LSN guard so replays don't add versions. Point-in-time join in `fct_orders`.

**Q14 🟡 How do you handle duplicates in the clickstream?** *(06)*
`dropDuplicates(event_id)` within the batch, and MERGE insert-if-not-exists on `(event_id, event_date)` across batches; partition by event date so the MERGE prunes.

**Q15 🟡 How do you handle bad records?** *(06, 08)*
Quarantine table with the raw value and a reason; never drop silently; alert when the rate passes a threshold; fix and replay from quarantine.

**Q16 🟡 How do you handle late-arriving data?** *(03, 07)*
CDC updates old orders (late refunds) in silver; marts are rebuilt; incremental models use a look-back window (3 days for events); the dashboard says when numbers are final.

**Q17 🟡 What's a dbt incremental model with `delete+insert`?** *(07)*
On incremental runs it selects only recent data, deletes target rows with matching keys, and inserts the new ones: rerun-safe, handles updates within the window.

**Q18 🔴 Why publish Parquet snapshots instead of reading Delta directly?** *(07)*
The local warehouse is a separate engine; a pinned snapshot plus manifest gives lineage to a Delta version. In the cloud you'd read Delta/Iceberg directly (UniForm, external tables, `delta_scan`) and drop the copy.

**Q19 🔴 Where should SCD2 live: silver, dbt snapshots, or the warehouse?** *(06, ADR 0003)*
One place, close to the source of truth, so all consumers share versions. Silver with CDC gives exact change times; dbt snapshots only see the state at each run (they miss intermediate changes).

**Q20 🔴 What happens if the same customer moves twice in one batch?** *(06)*
In this design the moves collapse to the last one. To keep every version, explode changes ordered by LSN and apply them sequentially, or build versions with window functions (lead of updated_at) over all changes.

## C. Quality, orchestration and operations (Q21–Q30)

**Q21 🟢 What checks run before the dashboard updates?** *(08)*
Reconcile with Postgres, freshness, volume vs trailing mean (warning), quarantine rate, dbt results. Errors block and alert.

**Q22 🟡 Why reconcile with the source instead of trusting dbt tests?** *(08, 12)*
dbt tests check internal consistency. In the CDC-outage drill every test passed while the warehouse had zero orders for the day; only the source comparison caught it.

**Q23 🟡 What is write-audit-publish?** *(08)*
Build into a private location, run checks there, and atomically swap into the published location only on success: consumers never see unchecked data.

**Q24 🟡 How did you set retries in Airflow, and why differently per task?** *(09)*
I/O tasks retry with exponential backoff (network blips heal); dbt and quality don't (bad data doesn't heal). Plus execution timeouts and a failure callback that alerts.

**Q25 🟡 Why `max_active_runs=1`?** *(09)*
Days must be processed in order: CDC state, SCD2 and incremental look-backs assume it. Parallel days could apply changes out of order.

**Q26 🟡 How do you backfill?** *(09, runbook)*
`airflow dags backfill` over the date range (or loop the runner); every task is idempotent and parameterised by the day; days run in order.

**Q27 🟡 How do you monitor the platform?** *(12)*
Run log with durations and row counts, data-check results on the dashboard, alerts with rerun commands, connector status, consumer lag, slot lag.

**Q28 🔴 Describe a failure you tested and what you learned.** *(12)*
CDC outage: paused Debezium, the gate blocked the day and alerted, resuming replayed WAL from the slot, one rerun fixed it. Learned: reconciliation is the only check that sees "missing", and slot lag must be alerted on.

**Q29 🔴 How do you test a Spark pipeline?** *(11)*
Pure functions for transforms, unit tests with tiny hand-made inputs on local Spark + Delta (replay, stale change, time zone, SCD2), dbt tests on outputs, an e2e test comparing source and warehouse, and failure drills.

**Q30 🔴 What does your CI run and what does it skip?** *(11)*
Lint, unit tests, dbt parse, DAG import, compose validation on every PR (~1 min). The e2e run with Docker happens after merge because it's slow.

## D. Scale, cloud and trade-offs (Q31–Q35)

**Q31 🟡 How would you run this on [AWS/Azure/GCP]?** *(13)*
Map each box (lesson 13), then mention private networking, secret store, least-privilege CDC user, multi-AZ Kafka, and IaC.

**Q32 🔴 What breaks at 100× volume?** *(13, docs/architecture.md)*
Daily full mart rebuilds → incremental; the Parquet copy → direct table-format reads; more Kafka partitions; continuous streaming; clustering on keys/dates; OPTIMIZE and compaction; cost controls.

**Q33 🔴 When would you not use Kafka here?** *(13)*
Small scale and daily freshness: a managed CDC/ELT tool (Fivetran, Datastream, DMS) straight to the warehouse is cheaper and simpler. Kafka pays off with many consumers, real-time needs or high volume.

**Q34 🔴 What would you change if the business wanted 1-minute freshness?** *(04, 15)*
Continuous triggers, streaming aggregates for the real-time tiles, a faster quality signal (per-batch checks + periodic reconciliation), always-on compute cost, and a serving store built for low latency.

**Q35 🔴 What's the weakest part of your design?** *(14)*
Honest answer, e.g. marts are rebuilt before the gate (no WAP yet), multi-change batches collapse SCD2 versions, and there's no schema registry, so a breaking source change would be caught late. Then say how you'd fix each.

---

**Next:** [18: Practice Plan and Checklist](18-practice-plan-and-checklist.md)

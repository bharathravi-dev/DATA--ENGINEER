# 16: Interview Questions

> 25 questions in the order interviewers usually escalate, then rapid-fire. Answer out loud first, then check the lesson.

## Fundamentals
1. **What is the micro-batch model in Structured Streaming?** A stream is an unbounded table; the same DataFrame query runs incrementally each trigger over new data. Each batch's offsets are logged before it runs and committed after the sink write. → [01](01-micro-batch-model.md)
2. **Batch vs streaming code in Spark: what changes?** `readStream`/`writeStream`, a checkpoint, an output mode and a trigger; no actions like `count()`; stateful operations keep state across batches.
3. **Which sources and sinks give exactly-once?** Replayable sources (Kafka, files, Delta) + idempotent sinks (Delta, foreachBatch with MERGE or txnVersion). Kafka sink is at-least-once. → [02](02-sources-and-sinks.md)
4. **What is Auto Loader and why use it over the file source?** Databricks `cloudFiles`: scalable file discovery (notifications/incremental listing), schema inference and evolution, rescued data column. → [02](02-sources-and-sinks.md)
5. **Explain the three output modes.** Append = final rows only (needs watermark for aggregations); update = changed rows (upsert sink); complete = whole result (small aggregates). → [03](03-output-modes.md)
6. **availableNow vs once vs processingTime?** → [04](04-triggers.md)

## Fault tolerance ⭐
7. **How does Structured Streaming recover from a crash without duplicates?** Write-ahead offsets → run → commit; uncommitted batch replays with the same offsets; idempotent sink skips it. → [05](05-checkpointing-fault-tolerance.md)
8. **What's in a checkpoint folder?** metadata, offsets, commits, state, sources.
9. **What code changes are safe with an existing checkpoint?** Stateless changes (filters, projections) yes; changing aggregation keys, stateful ops, shuffle partitions no.
10. **How do you make writes inside foreachBatch idempotent?** `txnAppId` + `txnVersion=batch_id`, or MERGE on a key.
11. **The job was down longer than Kafka retention. What now?** `failOnDataLoss` fails it; backfill from bronze/source, then restart knowingly. Size retention for the worst outage.

## Watermarks, windows, joins ⭐⭐
12. **What is a watermark?** Max event time − delay; decides when windows are final and when state is dropped; very late data is dropped. → [06](06-watermarks-late-data.md)
13. **How do you choose the watermark delay?** From measured lateness (p99); trade-off between completeness and latency/state.
14. **An event arrives older than the watermark. Is it always dropped?** Not always: for window aggregations it's counted if its window is still open (exercise 13); guaranteed counted only if within the delay.
15. **Tumbling vs sliding vs session windows.** → [07](07-windowed-aggregations.md)
16. **Why do stream-stream joins need watermarks and a time condition?** Otherwise both sides stay in state forever; outer joins can't decide when to emit NULL rows. → [08](08-stream-joins.md)
17. **A stream-static join with a slowly arriving dimension: what goes wrong?** Earlier facts never get the late dimension row; fix with batch backfill, retry table or stream-stream join.
18. **What's the global watermark with two input streams?** The minimum by default; one slow stream holds back output.
19. **How does `dropDuplicatesWithinWatermark` differ from `dropDuplicates`?** State for each key expires with the watermark instead of growing forever.

## foreachBatch and CDC ⭐⭐
20. **How do you upsert a stream into Delta?** foreachBatch: dedupe per key, MERGE with a version guard. → [09](09-foreachbatch-merge.md)
21. **Log-based vs query-based CDC.** → [10](10-what-is-cdc.md)
22. **Describe a Debezium change event.** op, before, after, source (LSN, table, ts), ts_ms; keyed by PK; tombstone after delete. → [11](11-debezium-kafka.md)
23. **How do you apply CDC events to Delta correctly?** Skip tombstones, latest per key by LSN, MERGE delete/update/insert with `s.lsn > t.lsn`; CDF for downstream; `APPLY CHANGES`/`AUTO CDC` on Databricks. → [12](12-applying-cdc-to-delta.md)
24. **What problems does out-of-order or duplicate CDC delivery cause and how do you handle them?** Older values overwriting newer ones, resurrected deleted rows; sequence guard by LSN, soft deletes/tombstone tracking.
25. **Design: real-time revenue dashboard from order events + restaurant changes.** Walk through the mini project. → [13](13-mini-project-realtime-revenue.md)

## Rapid-fire
| Q | A |
|---|---|
| Default output mode? | append |
| Default trigger? | As fast as possible (next batch when the previous ends) |
| Where does Spark store Kafka offsets? | In the checkpoint, not in Kafka consumer groups |
| `startingOffsets` used on restart? | No, only without a checkpoint |
| Watermark moves when? | End of each batch; never backwards |
| State store for big state? | RocksDB |
| Kafka sink guarantee? | At-least-once |
| CDF column names? | `_change_type`, `_commit_version`, `_commit_timestamp` |
| Debezium op for snapshot rows? | `r` |
| Postgres setting for logical decoding? | `wal_level=logical` (+ replication slot) |

---

**Next:** [17: Practice Plan and Checklist](17-practice-plan-and-checklist.md)

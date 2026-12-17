# 17: Practice Plan and Checklist

## 5-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Lessons 01–02, labs 01–02, exercises 1–5 | You can explain the unbounded table, offsets in the checkpoint, and which sinks are exactly-once |
| 2 | Lessons 03–05, labs 03–05, exercises 6–12 | You can explain output modes, pick a trigger for an SLA, and describe the checkpoint protocol from memory |
| 3 | Lessons 06–08, labs 06–08, exercises 13–17 | You can walk through a watermark timeline on a whiteboard and explain stream-stream join state |
| 4 | Lessons 09–12, labs 09–12, exercises 18–22 | You can write the CDC MERGE without looking |
| 5 | Lesson 13: `./run_local.sh`, then "make it yours" 1 and 2; interview questions | You can tell the mini project story and defend each design decision |

## Roadmap checklist (Chapter 14)
### 14.1 Structured Streaming
- [ ] Micro-batch model, `readStream` / `writeStream` → [01](01-micro-batch-model.md)
- [ ] Sources (Kafka, files, Auto Loader) and sinks (Delta, Kafka) → [02](02-sources-and-sinks.md)
- [ ] Output modes: append, update, complete → [03](03-output-modes.md)
- [ ] Triggers: processingTime, availableNow, once → [04](04-triggers.md)
- [ ] Checkpointing and fault tolerance → [05](05-checkpointing-fault-tolerance.md)
- [ ] Watermarking and late data → [06](06-watermarks-late-data.md)
- [ ] Windowed aggregations (tumbling, sliding, session) → [07](07-windowed-aggregations.md)
- [ ] Stream-static and stream-stream joins → [08](08-stream-joins.md)
- [ ] `foreachBatch` (MERGE into Delta) → [09](09-foreachbatch-merge.md)

### 14.2 Change Data Capture
- [ ] What CDC is: log-based vs query-based → [10](10-what-is-cdc.md)
- [ ] Debezium + Kafka → [11](11-debezium-kafka.md)
- [ ] Applying CDC to Delta (`MERGE`, `APPLY CHANGES` in DLT) → [12](12-applying-cdc-to-delta.md)

## Self-check
- [ ] I can explain exactly-once as replayable source + write-ahead offsets + idempotent sink.
- [ ] Given events and a watermark delay, I can say which windows are emitted when.
- [ ] I can write a foreachBatch CDC MERGE that survives duplicates, out-of-order events and deletes.

When finished: `project/kafka.sh stop` (add `--clean` to delete Kafka data).

Next chapter: [Chapter 15: NoSQL (Cassandra)](../chapter-15-nosql-cassandra/README.md)

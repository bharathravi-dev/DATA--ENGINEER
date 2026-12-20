# 05: Checkpoints, Savepoints and Exactly-Once

> Flink's fault tolerance: it periodically takes a consistent **checkpoint** of every operator's state and every source's position. After a failure it rewinds to the last checkpoint and replays. A **savepoint** is the same thing taken on purpose, for upgrades and migrations. With a transactional sink, results are **exactly-once** end to end.

**Code:** [project/labs/lab_05_checkpoints_exactly_once.py](project/labs/lab_05_checkpoints_exactly_once.py), job [project/jobs/orders_pipeline.sql](project/jobs/orders_pipeline.sql) · **Output:** [results/lab_05_checkpoints_exactly_once.txt](project/results/lab_05_checkpoints_exactly_once.txt) (Docker: Kafka + Flink 2.2 session cluster)

---

## 1. The lab
```
1) produced 629 events, job be4890da running with 2 TaskManagers; 2 checkpoints completed
2) killed foodrun-flink-taskmanager-2 (it ran the job's tasks) while producing 210 more events:
   job restarted 1 time(s) from the last checkpoint, running again after 22 s on the surviving TaskManager
3) stopped with savepoint /savepoints/savepoint-be4890-03021ea67115
   produced the last 210 events while it was down; new job b8f98a3c restored from the savepoint
4) orders_out (read_committed): 1049 records for 1049 input events; each input exactly once: True
   orders_out (read_uncommitted): 1189 records, 140 more: rows written by transactions that were aborted at the crash and replayed
   city_5min: 48 window rows, duplicate windows: 0; equal to Python for every window closed by the final watermark: True
```
The crash happened while Kafka transactions were open. Flink aborted them and replayed from the checkpointed offsets, so the 140 rows written before the crash were written **again**. A `read_committed` consumer never saw the aborted copies; a `read_uncommitted` one saw both. Exactly-once is a contract between Flink and every downstream reader.

## 2. How a checkpoint works (Chandy–Lamport style)
1. The JobManager injects a **checkpoint barrier** into every source.
2. Each source records its position (Kafka offsets) and forwards the barrier.
3. Each operator, once barriers from all inputs arrive (**alignment**), snapshots its state asynchronously and forwards the barrier.
4. Sinks pre-commit (Kafka: flush the open transaction).
5. When every task has acknowledged, the checkpoint is complete; sinks then **commit** (two-phase commit).

| Setting | Lab value | Notes |
|---|---|---|
| `execution.checkpointing.interval` | 5 s | Production: 30 s–5 min. Sink commit latency = interval |
| Mode | EXACTLY_ONCE | AT_LEAST_ONCE skips alignment (lower latency, duplicates on recovery) |
| `state.backend.type` | rocksdb | Incremental checkpoints upload only changed files |
| Unaligned checkpoints | off | Turn on when backpressure makes barriers slow; checkpoints include in-flight data |
| `restart-strategy` | fixed-delay, 10 attempts, 2 s | Production: exponential-delay |
| `heartbeat.timeout` | 10 s | Default 50 s; it's how long a dead TaskManager goes unnoticed |

## 3. Savepoints
| | Checkpoint | Savepoint |
|---|---|---|
| Triggered by | Flink, periodically | You (`stop --savepoint`, REST, operator) |
| Purpose | Failure recovery | Upgrades, rescaling, moving clusters, Flink version upgrades, A/B |
| Format | Can be backend-native/incremental | Canonical (portable) by default |
| Lifetime | Old ones deleted automatically | Kept until you delete them |

```bash
# REST (what the lab does): stop with a savepoint, then start the new version from it
curl -X POST localhost:8081/jobs/<jid>/stop -d '{"drain": false, "targetDirectory": "file:///savepoints"}'
# SQL client: SET 'execution.state-recovery.path' = '/savepoints/savepoint-...'; then submit the job again
```
**Upgrades that keep state:** give stateful operators stable **UIDs** in DataStream (`.uid("dedup")`); Flink SQL plans can change between versions, so for SQL use **compiled plans** (`COMPILE PLAN`) for state-compatible upgrades, or accept a state reset for big query changes. Changing a key, a state type or a serializer usually breaks compatibility.

## 4. Exactly-once, end to end
Exactly-once *processing* is internal: state reflects each event once. End-to-end needs:
- A **replayable source** (Kafka, Kinesis, files, CDC log).
- A sink that is either **transactional** (Kafka with `sink.delivery-guarantee = exactly-once` and a `transactional-id-prefix`; Paimon, Iceberg and Delta commits on checkpoint) or **idempotent** (upsert by key into a database or Paimon).
- Readers with **read_committed** isolation.
- Kafka `transaction.timeout.ms` (Flink side) ≤ the broker's `transaction.max.timeout.ms` (15 min default), and longer than the maximum expected downtime, or transactions are aborted and data lost.

## 5. Restart strategies and failover
Region failover restarts only the tasks connected to the failed one (pipelined regions); all-to-all shuffles make the region the whole job. Exponential-delay restart avoids hammering a broken dependency. Watch `numRestarts` and alert on restart loops.

## Check yourself
1. Why did a read_uncommitted consumer see 140 extra rows?
2. You change a job's parallelism from 4 to 8. Checkpoint or savepoint, and what limits how far you can scale?
3. Your Flink job writes to Postgres with plain INSERTs. Is it exactly-once? How would you fix it?

---

**Next:** [06: Flink SQL: Changelogs, Deduplication and Streaming Joins](06-flink-sql-changelogs-joins.md)

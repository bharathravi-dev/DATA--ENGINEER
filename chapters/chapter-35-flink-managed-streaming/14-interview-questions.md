# 14: Interview Questions

> Flink and streaming questions asked for senior data engineer and architect roles. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Architecture (Q1–Q6)

**Q1 🟢 What are the JobManager and TaskManager?** *(01)*
The JobManager coordinates: builds the execution graph, schedules tasks into slots, triggers checkpoints and handles failover. TaskManagers are worker JVMs that run tasks in slots.

**Q2 🟢 What is operator chaining?** *(01, 02)*
Operators connected by a FORWARD edge with the same parallelism run in one thread, so records pass by method call with no serialization or network. `key_by` breaks a chain with a HASH shuffle.

**Q3 🟡 What is slot sharing, and how did it affect lab 05?** *(01)*
A slot can hold one subtask of each operator, so a job needs as many slots as its maximum parallelism. With parallelism 2 and 2 slots per TaskManager, the whole job sat on one TaskManager; killing the other changed nothing.

**Q4 🟡 What are key groups and max parallelism?** *(01, 08)*
Keys hash into a fixed number of key groups (= max parallelism); subtasks own ranges of them. Rescaling moves whole key groups. Max parallelism can't change without losing keyed state, so set it high (e.g. 720) up front.

**Q5 🟡 Application mode vs session mode?** *(01)*
Application mode: one cluster per job, isolated, the production default (Kubernetes operator, managed services). Session mode: shared cluster for many jobs, quicker submission, weaker isolation.

**Q6 🔴 What changed in Flink 2.0?** *(01)*
DataSet API, Scala API, legacy SourceFunction/SinkFunction and per-job mode removed; Java 17 default; disaggregated state with the ForSt backend; materialized tables; later 2.1/2.2 added ML_PREDICT, VECTOR_SEARCH, VARIANT, delta joins and process table functions.

## B. Time and windows (Q7–Q12)

**Q7 🟢 Event time vs processing time?** *(03)*
Event time is when it happened (in the data); processing time is when Flink sees it. Event time gives correct, replayable results; processing time is lower latency but changes on replay and misplaces backlogs.

**Q8 🟢 What is a watermark?** *(03)*
A marker saying "no more events with time ≤ W expected". Windows ending at or before W fire. Typically W = max event time seen − allowed out-of-orderness.

**Q9 🟡 How do you choose the watermark delay?** *(03)*
From the measured lateness distribution and the latency the consumer needs. Lab 03: 5 s dropped 4 of 361 events; 10 min dropped none but delayed every window 10 minutes.

**Q10 🟡 What happens to late events, and what are your options?** *(03)*
Dropped by default. Options: allowed lateness (re-fire updated results), side outputs (keep and reconcile later), a larger watermark delay, or batch correction. Lab 03: 3 re-fires and 1 side-output event.

**Q11 🟡 Why can one idle partition freeze a whole job?** *(03, 13 §8)*
The source watermark is the minimum over partitions. An idle partition never advances, so nothing fires. Configure idleness timeouts.

**Q12 🟡 Tumbling, hopping, cumulating, session: give a use for each.** *(03)*
Tumbling: revenue per 5 min. Hopping: 15-min moving average every 5 min. Cumulating: running total since the start of the hour. Session: user activity bursts separated by inactivity.

## C. State and fault tolerance (Q13–Q20)

**Q13 🟢 What kinds of keyed state are there?** *(04)*
ValueState, ListState, MapState, ReducingState, AggregatingState; plus broadcast and operator state.

**Q14 🟡 How do event-time timers work, and what's the trap?** *(04)*
They fire when the watermark passes the timestamp. Watermarks advance periodically, so an event can be processed after its deadline but before the timer fires. Lab 04 missed 3 alerts until the function compared event times itself.

**Q15 🟡 How do you keep state from growing forever?** *(04, 08)*
Clear state when a key completes, state TTL as a safety net, bounded-lifetime keys, and monitor checkpoint size trends.

**Q16 🟡 RocksDB vs heap vs ForSt?** *(04)*
Heap: small state, fastest. RocksDB: large state on local disk, incremental checkpoints, the usual production choice. ForSt: state in object storage with a local cache, fast rescaling/recovery for huge state; newer.

**Q17 🟡 Explain how a checkpoint works.** *(05)*
Barriers flow from sources with the data; each operator snapshots state when barriers from all inputs arrive (alignment); sinks pre-commit; when all tasks ack, the checkpoint completes and sinks commit. Recovery rewinds sources to the checkpointed offsets.

**Q18 🟡 Checkpoint vs savepoint?** *(05)*
Checkpoints are automatic, for failure recovery, and expire. Savepoints are manual, portable, and kept: for upgrades, rescaling, migrations and Flink version upgrades.

**Q19 🔴 How does Flink achieve end-to-end exactly-once with Kafka?** *(05)*
Replayable source offsets in the checkpoint, transactional Kafka sink with two-phase commit tied to checkpoints, and read_committed consumers. Lab 05: after a crash mid-transaction, read_committed saw 1049 records for 1049 inputs; read_uncommitted saw 140 extra from aborted transactions. Keep transaction timeouts within the broker's maximum.

**Q20 🔴 Aligned vs unaligned checkpoints?** *(05, 08)*
Aligned waits for barriers from all inputs (exactly-once without storing in-flight data) but stalls under backpressure. Unaligned lets barriers overtake buffered data and stores those buffers in the checkpoint: checkpoints finish under backpressure at the cost of size.

## D. Flink SQL and CDC (Q21–Q27)

**Q21 🟢 Which Flink SQL queries produce updates rather than appends?** *(06)*
Unwindowed GROUP BY, regular joins, Top-N without windows, dedup keeping the last row. Windowed aggregations, interval and temporal joins are append-only.

**Q22 🟡 How do you deduplicate in Flink SQL?** *(06)*
`ROW_NUMBER() OVER (PARTITION BY id ORDER BY proctime) = 1` keeps the first (append-only); ordering by event time DESC keeps the last (updates). Set state TTL to the duplicate window.

**Q23 🟡 Regular, interval, temporal and lookup joins: when each?** *(06)*
Regular: small bounded tables (state grows forever). Interval: event-to-event within a time range. Temporal: the version of a dimension valid at the event's time. Lookup: enrich from an external database at processing time.

**Q24 🟡 How do you detect that something didn't happen (no delivery in 45 min)?** *(04, 06, 11)*
Event-time timers in a KeyedProcessFunction, or an interval LEFT JOIN keeping unmatched rows; the mini project's SQL version gave the same 24 alerts as lab 04.

**Q25 🟡 What is Flink CDC, and how is it different from Debezium + Kafka?** *(07)*
Flink reads the snapshot and the database log itself (using Debezium internally) with a lock-free incremental snapshot and exactly-once handoff, writing straight to sinks. Debezium + Kafka adds a durable, shareable log for many consumers.

**Q26 🟡 Why did lab 07's job fail on the first UPDATE?** *(07)*
Postgres logged no before-image (REPLICA IDENTITY DEFAULT), and the connector needs one for UPDATE/DELETE. Fix with `REPLICA IDENTITY FULL` or upsert changelog mode.

**Q27 🔴 Paimon vs Iceberg for a streaming lakehouse?** *(07)*
Paimon: LSM primary-key tables built for Flink streaming upserts, merge engines, sequence fields, changelog producers for downstream streaming reads. Iceberg: broadest engine ecosystem, commits per checkpoint, v3 deletion vectors. Many teams stream into Paimon (or Fluss) and expose Iceberg-compatible snapshots for batch engines.

## E. Operations and architecture (Q28–Q35)

**Q28 🟡 Lag is growing. How do you find the bottleneck?** *(08)*
Web UI backpressure: the first operator that's busy (not backpressured) downstream of backpressured ones is the bottleneck. Then check skew, slow external calls (async I/O), Python UDFs, GC and RocksDB.

**Q29 🟡 How do you handle a hot key?** *(08)*
SQL mini-batch + two-phase aggregation, split distinct aggregation; DataStream key salting with a second aggregation; or a different key.

**Q30 🟡 How do you upgrade a stateful job safely?** *(05, 08)*
UIDs on stateful operators, stop with savepoint, compatible serializers (avoid Kryo), restore the new version from the savepoint; SQL via compiled plans; test on a state copy first.

**Q31 🟡 What do you monitor on a Flink job?** *(08)*
Consumer lag, backpressure/busy time, checkpoint duration/size/failures, restarts, watermark lag, late records dropped, memory and GC.

**Q32 🔴 Flink vs Spark Structured Streaming vs Kafka Streams?** *(10)*
Flink: ms latency, rich event-time and large state, needs a cluster. Spark: micro-batch, great for streaming ETL into Delta and Spark teams (real-time mode narrows the latency gap with limits). Kafka Streams: a library inside services, Kafka-only, no cluster.

**Q33 🔴 Managed Flink options and trade-offs?** *(09)*
AWS MSF (KPU-hours, Flink 2.2, some features unsupported), Confluent Cloud Flink SQL (CFU-minutes, serverless SQL on topics), Ververica, Alibaba; or the Kubernetes operator yourself for full control.

**Q34 🔴 Design FoodRun's live order tracking and SLA alerting.** *(11)*
Kafka order and rider events (key = order_id) → Flink: dedup, event-time windows for city dashboards, Paimon PK table with sequence field for current status, SLA alerts via interval left join or timers, exactly-once Kafka outputs → dashboards and alerting. Watermark from measured lateness, idleness timeouts, TTL on state, checkpoints every 30–60 s, savepoint-based upgrades, nightly batch reconciliation.

**Q35 🔴 When would you *not* use Flink?** *(10)*
When minutes of latency are fine (scheduled batch or micro-batch is cheaper and simpler), when logic lives inside one service (Kafka Streams), when the team has no capacity to run it and no managed option fits, or when a streaming database serves the need with plain SQL.

## Rapid fire
| Question | Answer |
|---|---|
| Default watermark interval? | 200 ms (`pipeline.auto-watermark-interval`) |
| Sink that writes only latest per key to Kafka? | `upsert-kafka` |
| SQL syntax for a temporal join? | `FOR SYSTEM_TIME AS OF o.ts` |
| Window TVF for running totals? | `CUMULATE` |
| Kafka setting readers need for exactly-once? | `isolation.level=read_committed` |
| Broker cap on transaction timeout (default)? | `transaction.max.timeout.ms` = 15 min |
| How to keep the newest row by event time in Paimon? | `sequence.field` |
| What Postgres needs for CDC updates/deletes? | `wal_level=logical`, a slot, REPLICA IDENTITY FULL |
| Metric for restart loops? | `numRestarts` |
| AWS MSF unit? | KPU (1 vCPU, 4 GB) |
| Confluent Flink unit? | CFU, billed per minute |
| Spark version with real-time mode? | 4.1 |

---

**Next:** [15: Practice Plan and Checklist](15-practice-plan-and-checklist.md)

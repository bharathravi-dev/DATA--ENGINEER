# 15: Practice Plan and Checklist

## 2-week plan
| Days | Do | Done when |
|---|---|---|
| 1 | Lesson 01; `cd project && infra/up.sh`; open the Flink UI at localhost:8081 | You can draw JobManager, TaskManagers, slots and chaining |
| 2 | Lesson 02; lab 02 | You can explain why reduce emitted 361 results and where the shuffle is |
| 3–4 | Lesson 03; lab 03; exercises 1, 4 | You can predict dropped events from the watermark rule |
| 5 | Lesson 04; lab 04; exercise 7 | You can explain the timer trap and write a KeyedProcessFunction from memory |
| 6–7 | Lesson 05; lab 05 | You can explain the 140 extra uncommitted rows and take/restore a savepoint by hand |
| 8 | Lesson 06; lab 06; exercises 3, 5, 6 | You can say which queries emit changelogs and pick the right join |
| 9 | Lesson 07; lab 07 | You can explain REPLICA IDENTITY FULL and Paimon's sequence.field |
| 10 | Lessons 08–09; exercise 8 | You can walk through a lag/backpressure investigation |
| 11 | Lesson 10; exercises 9–11 | You can argue Flink vs Spark vs Kafka Streams for three cases |
| 12 | Mini project (lesson 11) | `all checks pass: True` and you can tell the interview story |
| 13 | Optional exercise 12 on a cloud account; review `real_cloud/` | You can deploy a job with the Kubernetes operator or a managed service |
| 14 | Interview questions 1–35 aloud | You can answer Q17, Q19, Q34 and Q35 in 2 minutes each |

## Roadmap checklist
- [ ] I can explain Flink's runtime: JobManager, TaskManagers, slots, chaining, key groups
- [ ] I can write DataStream pipelines with key_by, windows and process functions
- [ ] I can choose watermark delays from lateness data and handle late events three ways
- [ ] I can use keyed state, timers and TTL, and keep state bounded
- [ ] I can explain checkpoints, savepoints, two-phase commit and read_committed
- [ ] I can recover a job from a crash and upgrade it from a savepoint
- [ ] I can write Flink SQL windows, dedup, Top-N, OVER windows and the four join types
- [ ] I can say which queries produce changelogs and which sinks accept them
- [ ] I can build CDC from Postgres into a Paimon/Iceberg table
- [ ] I can diagnose backpressure, skew, checkpoint failures and state growth
- [ ] I can compare AWS MSF, Confluent Cloud Flink and self-managed Flink on Kubernetes
- [ ] I can choose between Flink, Spark Structured Streaming, Kafka Streams, Beam and streaming databases

## Practice project ideas
1. Rewrite lab 04 in Java with a test harness, and compare throughput with the Python version.
2. Add a rider-location stream and compute live ETAs with keyed state and a broadcast stream of traffic factors.
3. Stream the mini project's `order_status` table into DuckDB or Trino every minute and build a small dashboard (Ch 30).

---

**Next chapter:** [Chapter 36: AI-Era Data Engineering](../chapter-36-ai-era-data-engineering/README.md)

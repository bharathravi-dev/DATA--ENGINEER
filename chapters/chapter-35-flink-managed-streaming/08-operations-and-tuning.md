# 08: Running Flink in Production

> Most Flink incidents are not bugs in the logic: they're **backpressure**, **checkpoints that time out**, **state that keeps growing**, **skewed keys**, and **upgrades that lose state**. This lesson is the on-call checklist.

---

## 1. What to monitor
| Metric (Flink name) | Healthy | If not |
|---|---|---|
| Consumer lag (`records-lag-max`, Kafka group lag) | Flat, near zero | Job too slow or stuck: check backpressure |
| `backPressuredTimeMsPerSecond`, `busyTimeMsPerSecond` | Busy < ~70% | The first busy operator after a backpressured one is the bottleneck |
| Checkpoint duration and size, `numberOfFailedCheckpoints` | Duration ≪ interval | Backpressure, slow storage, huge state |
| `lastCheckpointSize` trend | Stable | State leak: missing TTL or cleanup |
| `numRestarts` | 0 | Restart loop: read the exception history (`/jobs/<id>/exceptions`) |
| `currentOutputWatermark`, watermark lag | Close to wall clock | Idle partition, stuck source |
| `numLateRecordsDropped` | Small, known | Watermark too aggressive |
| JVM heap, RocksDB memory, GC time | Stable | Memory tuning, state size |

The Flink web UI (port 8081 in lab 05) shows backpressure per operator, checkpoint history, flame graphs and the exception history. Export metrics to Prometheus/Grafana or the cloud's monitoring.

## 2. Backpressure
Flink uses credit-based flow control: a slow operator stops granting credits, buffers fill upstream, and the source slows down. No data loss, but lag grows and **aligned checkpoints wait** for barriers stuck behind full buffers.
Fixes, in order: find the bottleneck operator → fix it (slow external call → async I/O; skew → better key or two-phase aggregation; expensive Python UDF → SQL or Java) → raise its parallelism → **unaligned checkpoints** or **buffer debloating** so checkpoints complete despite backpressure.

## 3. Data skew
One hot key (a big city, a celebrity restaurant) makes one subtask the bottleneck. In SQL turn on **mini-batch** and **two-phase (local-global) aggregation**:
```sql
SET 'table.exec.mini-batch.enabled' = 'true';
SET 'table.exec.mini-batch.allow-latency' = '2s';
SET 'table.exec.mini-batch.size' = '5000';
SET 'table.optimizer.agg-phase-strategy' = 'TWO_PHASE';
SET 'table.optimizer.distinct-agg.split.enabled' = 'true';    -- COUNT(DISTINCT) on skewed keys
```
In DataStream, salt the key (`city + random(0..7)`), pre-aggregate, then aggregate again by the real key.

## 4. Sizing and memory
- Parallelism ≈ Kafka partitions for the source (more subtasks than partitions sit idle). Set **max parallelism** (key groups) high enough for future scaling (it can't change without losing keyed state): 720 or 1440 are common.
- TaskManager memory has separate pools: JVM heap, managed memory (RocksDB, batch sorting), network buffers, overhead. Give RocksDB jobs a larger managed fraction.
- One slot per core is a reasonable start.

## 5. Scaling
| Option | How |
|---|---|
| Manual | Stop with savepoint → restart with new parallelism |
| **Adaptive scheduler / reactive mode** | Job uses whatever TaskManagers exist; add TMs to scale out |
| **Kubernetes operator autoscaler** | Measures true processing rate per operator and sets parallelism per vertex to a target utilisation (`job.autoscaler.target.utilization: 0.7` in `real_cloud/k8s/flink-deployment.yaml`) |
| Managed services | AWS MSF autoscaling by KPU; Confluent Cloud autopilot by CFU |

Disaggregated state (ForSt) makes rescaling and recovery much faster because state isn't downloaded to local disks first.

## 6. Upgrades without losing state
1. Give every stateful DataStream operator a `uid`.
2. Stop with savepoint; deploy the new version from it (the operator's `upgradeMode: savepoint` does this).
3. Keep serializers compatible: Avro/Protobuf or Flink POJO rules; avoid Kryo for state (Flink 2.x moved Kryo 2 → 5; AWS lists it as the main upgrade risk).
4. For SQL, use compiled plans for state-compatible upgrades, or plan a state reset with a backfill from the source.
5. Test the upgrade on a copy of production state first.

## 7. Testing
- Unit-test functions with Flink's test harnesses (`KeyedOneInputStreamOperatorTestHarness`) or plain Python for UDF logic.
- Integration-test with a mini-cluster and bounded inputs, as these labs do: deterministic data in, known answers out.
- Replay a day of production data into a staging job and compare with batch results.

## 8. Security
Kafka with TLS/SASL (or IAM on MSK), secrets from a vault or Kubernetes secrets (never in SQL files in git), network policies for the JobManager REST API (it can submit arbitrary code), and encryption for checkpoint storage.

## Check yourself
1. Lag is growing and checkpoints time out. Walk through your diagnosis.
2. Why must you choose max parallelism carefully at the start?
3. List the steps to upgrade a stateful DataStream job to a new version with a changed operator.

---

**Next:** [09: Managed Streaming Services](09-managed-streaming-services.md)

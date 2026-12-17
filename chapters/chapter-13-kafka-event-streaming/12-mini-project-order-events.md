# 12: Mini Project: FoodRun Order Events, Exactly-once in Effect ⭐⭐

> A realistic event pipeline on the 3-broker cluster: the app publishes order lifecycle events, a consumer group of three workers keeps a live revenue table, one worker **crashes mid-batch** and is replaced, broken events go to a dead-letter queue, and the final numbers match the ground truth to the paisa.

**Code:** [project/pipeline/order_events.py](project/pipeline/order_events.py) · tests: [project/tests/test_order_events.py](project/tests/test_order_events.py) · output: [project/results/mini_project.txt](project/results/mini_project.txt) · run: `./run_local.sh`

---

## 1. Design
```
app (idempotent producer, key = order_id, murmur2)
   └─► foodrun.order-events  (6 partitions, RF 3, min.insync 2)
          └─► consumer group "foodrun-revenue": worker-1, worker-2 (crashes after 700), worker-3, then worker-2b
                 per batch of ≤50, ONE SQLite transaction:
                   apply each event to `orders` (state machine, ignore seq ≤ stored)
                   upsert kafka_offsets(topic, partition, next_offset)
                 invalid events ─► foodrun.order-events.dlq (error + source offset in headers)
          on partition assignment: seek to the offsets stored in SQLite (not Kafka's committed offsets)
```
| Decision | Why |
|---|---|
| Key = `order_id` | All events of an order in one partition, in order (lesson 07); no hot keys |
| Idempotent producer | Retries can't duplicate or reorder (lesson 06) |
| Offsets stored **with** results | Result and progress commit atomically: a crash can't leave one without the other (lesson 06 §4) |
| Per-order `seq` check | Even if an event were delivered twice, it can't be applied twice or roll state back |
| State machine (`CREATED → ACCEPTED → DELIVERED/CANCELLED`) | Impossible events are rejected instead of corrupting totals |
| DLQ with headers | Bad events don't stop the pipeline and can be inspected and replayed |

## 2. Run
```
== 1. Produced 8853 events (3000 orders + bad events) in 0.61s, keyed by order_id ==
    per partition: [1533, 1385, 1505, 1515, 1452, 1463]
== 2. Consumer group run ==
    crashed: [('worker-2', 700)]  (died mid-batch; that batch and its offsets were rolled back)
    processed per worker: {'worker-1': 2918, 'worker-3': 2915, 'worker-2': 700, 'worker-2b': 2320}
    applied 8836, duplicates ignored 0, sent to DLQ 17
== 3. Result vs ground truth (delivered revenue per city) ==
    Bengaluru  lake    423501.96  truth    423501.96  OK
    Chennai    lake    423247.06  truth    423247.06  OK
    Hyderabad  lake    450494.88  truth    450494.88  OK
    Mumbai     lake    431270.27  truth    431270.27  OK
    Pune       lake    444651.39  truth    444651.39  OK
    all match: True | orders in table 3000 of 3000
== 4. Dead-letter queue: 17 events ==
    b'{not json'                                 error=Expecting property name enclosed in double quotes ... from=1:83
    b'{"order_id": 1000000000, "seq": 1, "stat'  error=invalid transition None -> DELIVERED from=1:163
```
How to read it:
- Worker-2 died partway through a batch after 700 events. Its in-flight batch was rolled back **together with its offsets**, so worker-2b (and the rebalanced others) re-read exactly that batch. Total processed = 700 + 2,918 + 2,915 + 2,320 = **8,853** = events produced: nothing skipped, nothing applied twice.
- "duplicates ignored 0" is the point: because offsets and results commit together, re-delivered events never reach the table as duplicates. The `seq` check is a second safety net (it would catch duplicates from a producer without idempotence, or a replay).
- The assignment lines in the output change several times: every join, crash and finish triggers a rebalance.
- 17 bad events (unparseable JSON and an impossible `None -> DELIVERED`) went to the DLQ with their source partition:offset.

## 3. Tests (5, all passing)
| Test | Proves |
|---|---|
| `test_generated_orders_follow_the_state_machine` | The simulator only emits valid lifecycles |
| `test_apply_event_ignores_redelivered_events` | Duplicates and old events can't change state or totals |
| `test_apply_event_rejects_impossible_transitions` | Bad events raise instead of applying |
| `test_key_is_order_id_so_each_orders_events_share_a_partition` | Keying |
| `test_end_to_end_with_a_crashing_worker_matches_ground_truth` | The whole thing on the real cluster (skipped if Kafka isn't running) |

## 4. Interview story
> "Order events go to Kafka keyed by order id with an idempotent producer. Consumers in a group keep a revenue table; each batch writes the results and the Kafka offsets in one database transaction, and on rebalance they seek to the stored offsets. We tested it by killing a worker mid-batch: totals matched the source exactly, and malformed events went to a dead-letter topic with their source offsets for replay."

## 5. Make it yours
1. Switch to Kafka-committed offsets (commit after each batch, after the DB commit) and kill a worker between the DB commit and the Kafka commit. Do duplicates appear? Does the `seq` check save you?
2. Add a "replay DLQ" script that reads the DLQ, fixes what it can, and re-publishes.
3. Add a `PICKED_UP` status between ACCEPTED and DELIVERED. What has to change, and is it a backward-compatible schema change?
4. Expose lag per partition every 5 seconds while the workers run, and alert when it grows for 3 checks in a row.
5. Write the events as Avro with the lab 08 registry.

Next: [13: Exercises](13-exercises.md)

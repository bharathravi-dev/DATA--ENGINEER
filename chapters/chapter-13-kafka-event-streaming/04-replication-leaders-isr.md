# 04: Replication, Leaders and Followers, ISR, acks

> Kafka survives broker failures by keeping copies of each partition on several brokers. This lesson stops brokers of the local cluster one by one and watches leaders move, the in-sync replica set shrink, and `acks=all` refuse writes it can't make durable.

## What you'll learn
- Replication factor, leader, followers, ISR (in-sync replicas)
- `acks=0/1/all` and `min.insync.replicas`: the durability contract
- What happens when brokers fail and come back
- Unclean leader election, rack awareness

**Lab:** [project/labs/lab_04_replication_isr.py](project/labs/lab_04_replication_isr.py) (stops and restarts brokers 2 and 3) · output in [results/labs/lab_04_replication_isr.txt](project/results/labs/lab_04_replication_isr.txt)

---

## 1. Healthy cluster
```
partition 0: leader  1 replicas [1, 2, 3] isr [1, 2, 3]
partition 1: leader  2 replicas [2, 3, 1] isr [1, 2, 3]
partition 2: leader  3 replicas [3, 1, 2] isr [1, 2, 3]
acks=all: 5/5 delivered
```
- Each partition has **one leader** (all reads and writes go to it by default) and **followers** that fetch from the leader.
- The **ISR** is the set of replicas that are caught up (within `replica.lag.time.max.ms`, 30 s default). Only ISR members can become leader cleanly.
- The first replica in the list is the **preferred leader**; Kafka spreads them so each broker leads some partitions.

## 2. One broker down
```
partition 0: leader  1 replicas [1, 2, 3] isr [1, 2]
partition 1: leader  2 replicas [2, 3, 1] isr [1, 2]
partition 2: leader  1 replicas [3, 1, 2] isr [1, 2]      <- broker 3 led this one; leadership moved to 1
acks=all: 5/5 delivered
```
Broker 3 dropped out of every ISR, partition 2 got a new leader within seconds, and clients followed automatically (they refresh metadata). With RF=3 and `min.insync.replicas=2`, losing one broker costs nothing.

## 3. Two brokers down
```
partition 0: leader  1 replicas [1, 2, 3] isr [1]
...
acks=all: 0/5 delivered, errors: ['_MSG_TIMED_OUT']
acks=  1: 5/5 delivered
```
- ISR (1) < `min.insync.replicas` (2): the broker answers `NOT_ENOUGH_REPLICAS` to `acks=all` writes; the client keeps retrying until `message.timeout.ms` and then reports a timeout. **Kafka refused to accept data it couldn't keep safe.**
- `acks=1` writes were accepted on a single copy. If broker 1's disk died now, they'd be gone. This is the trade: availability vs durability.
- With 2 of 3 KRaft controllers down, the metadata quorum is also lost (lesson 10): existing leaders keep serving, but no new elections or topic changes.

## 4. Recovery
```
partition 0: leader  1 replicas [1, 2, 3] isr [1, 2, 3]
partition 1: leader  1 replicas [2, 3, 1] isr [1, 2, 3]
partition 2: leader  1 replicas [3, 1, 2] isr [1, 2, 3]
acks=all: 5/5 delivered
messages in the topic: 20 (5 healthy + 5 one-down + 5 acks=1 + 5 recovered; ...)
```
Restarted brokers fetch what they missed and rejoin the ISR. Broker 1 still leads everything for now; Kafka moves leadership back to preferred replicas automatically (`auto.leader.rebalance.enable`, checked every 5 minutes) or on demand (`kafka-leader-election.sh --election-type preferred`).

## 5. The durability contract
| Setting | Typical production value | Why |
|---|---|---|
| `replication.factor` | 3 | Survive one broker loss with room to spare |
| `min.insync.replicas` | 2 | A write is "committed" only on 2+ brokers |
| producer `acks` | `all` | Wait for all in-sync replicas |
| producer `enable.idempotence` | true | No duplicates from retries (lesson 06) |
| `unclean.leader.election.enable` | false | Never elect an out-of-sync replica (would lose committed data) |
| `broker.rack` | AZ name | Spread replicas across availability zones |

RF=3 + min.insync=2 + acks=all means: you can lose one broker without losing data **or** availability; losing two keeps the data but stops `acks=all` writes. With **RF=3, min.insync=3**, any single broker loss stops writes: a common misconfiguration.

## 6. Followers and reads
Consumers read from leaders by default. Since Kafka 2.4, consumers can **fetch from the closest replica** (`client.rack` + `replica.selector.class` on brokers) to avoid cross-AZ data transfer costs in the cloud. Consumers never see messages above the high watermark (not yet replicated to the ISR), so a leader failover can't show them data that later disappears.

## Try it
1. Re-run the lab with `min.insync.replicas=3`. What happens in step 2?
2. Set the producer's `message.timeout.ms` to 60000 in step 3 and restart broker 2 while it's waiting. Do the `acks=all` messages eventually succeed?
3. Run `work/kafka_2.13-4.1.1/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --under-replicated-partitions` while a broker is down.

## Key takeaways
- Each partition has a leader and followers; the ISR is who's caught up.
- RF=3, `min.insync.replicas=2`, `acks=all`, idempotence on, unclean election off: lose one broker with no data loss and no downtime.
- `acks=1` stays available when replicas are missing, but can lose acknowledged data.

Next: [05: Retention and log compaction](05-retention-and-compaction.md)

# 02: Brokers, Topics, Partitions, Offsets

> The four words you'll use in every Kafka conversation. This lesson creates a real topic on the 3-broker cluster, writes to it with and without keys, and reads it back, so each word maps to something you've seen.

## What you'll learn
- Broker, cluster, topic, partition, replica, leader
- Offsets, log start offset (low watermark), log end offset (high watermark)
- Keys decide partitions; ordering exists only within a partition
- Offsets are positions you can seek to; reading doesn't delete

**Lab:** [project/labs/lab_02_topics_partitions_offsets.py](project/labs/lab_02_topics_partitions_offsets.py) · output in [results/labs/lab_02_topics_partitions_offsets.txt](project/results/labs/lab_02_topics_partitions_offsets.txt) (start the cluster first: `./kafka/start_cluster.sh`)

---

## 1. The vocabulary
| Term | Meaning |
|---|---|
| **Broker** | One Kafka server process. Stores partitions on disk and serves reads/writes. Our cluster has 3 (ports 9092–9094). |
| **Topic** | A named stream, e.g. `foodrun.order-events`. Logical only: the data lives in its partitions. |
| **Partition** | An ordered, append-only log file (split into segments). The unit of parallelism, ordering and placement. |
| **Replica** | A copy of a partition on another broker (replication factor 3 = 3 copies). |
| **Leader** | The replica that handles reads/writes for a partition; the others follow (lesson 04). |
| **Offset** | A message's position in its partition: 0, 1, 2, … Never reused. |
| **Record** | key (optional, bytes) + value (bytes) + timestamp + headers. Kafka doesn't care what's inside the bytes (lesson 08). |

## 2. A topic on the cluster
```
Topic: foodrun.orders.lab02  PartitionCount: 3  ReplicationFactor: 3  Configs: min.insy...
Topic: foodrun.orders.lab02  Partition: 0  Leader: 3  Replicas: 3,1,2  Isr: 3,1,2
Topic: foodrun.orders.lab02  Partition: 1  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
Topic: foodrun.orders.lab02  Partition: 2  Leader: 2  Replicas: 2,3,1  Isr: 2,3,1
```
Three partitions, each with three replicas, and the **leaders are spread** across brokers 1, 2 and 3 so the load is shared. You create topics with `kafka-topics.sh --create --topic X --partitions 6 --replication-factor 3` or an admin API (the labs use `AdminClient`).

## 3. Keys decide partitions
```
order-1  key=r1  -> partition 1 offset 0
order-2  key=r2  -> partition 2 offset 0
order-3  key=r3  -> partition 0 offset 0
order-4  key=r1  -> partition 1 offset 1
order-5  key=r1  -> partition 1 offset 2
...
order-9  key=r1  -> partition 1 offset 3
```
`partition = hash(key) % number_of_partitions`. Every `r1` event went to partition 1, with offsets 0, 1, 2, 3 in the order they were sent. Without a key, records are spread across partitions in batches:
```
partitions used: [2, 2, 2, 2, 2, 1, 1, 1, 1]
```
Use a key whenever related events must stay in order (all events of one order, one customer, one restaurant). Lesson 07 goes deeper.

## 4. Watermarks
```
partition 0: low=0 high=1 -> 1 messages
partition 1: low=0 high=8 -> 8 messages
partition 2: low=0 high=9 -> 9 messages
```
- **High watermark / log end offset**: the next offset to be written (strictly, the high watermark is the last offset replicated to all in-sync replicas; consumers can only read below it).
- **Low watermark / log start offset**: the oldest offset still kept. It moves forward when retention deletes old segments (lesson 05).
- Messages available = high − low. Partitions can be very uneven (1 vs 9 here): keys aren't spread perfectly.

## 5. Order exists within a partition only
```
read 18 messages; arrival order of partitions: [2, 2, 2, 2, 2, 2, 2, 2, 2, 0, 1, 1, 1, 1, 1, 1, 1, 1]
partition 1: ['0:order-1', '1:order-4', '2:order-5', '3:order-9', '4:anon-6', ...]
```
Inside partition 1 everything is in offset order. Across partitions there is **no** global order: the consumer happened to read all of partition 2 first. If you need total order for a topic you need one partition (and give up parallelism), which is rarely the right trade.

## 6. Reading doesn't delete: offsets are positions
```
re-read partition 1 (key r1's partition) from offset 1: [(1, 'r1', 'order-4'), (2, 'r1', 'order-5'), (3, 'r1', 'order-9'), ...]
```
A consumer can `seek` to any offset still retained and read again. That's how replays and backfills work, and why a bug in a consumer is recoverable: fix it, reset the group's offsets (`kafka-consumer-groups.sh --reset-offsets --to-datetime ...`), reprocess.

## 7. How many partitions?
- Partitions cap **consumer parallelism** in a group (6 partitions → at most 6 active consumers).
- Throughput: estimate target MB/s ÷ what one partition handles for your workload (often 5–10+ MB/s per partition ⚠️ measure yours), with headroom.
- Increasing later is possible but **remaps keys** (lesson 07); decreasing is impossible.
- Too many partitions cost memory, file handles and longer failovers. Typical starting points: 6–12 for a moderate topic, more for high-throughput ones.

## Try it
1. `work/kafka_2.13-4.1.1/bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic foodrun.orders.lab02 --property parse.key=true --property key.separator=:` then type `r1:hello`. Which partition did it land in? (Use `kafka-console-consumer.sh ... --from-beginning --property print.partition=true --property print.offset=true`.)
2. Create a topic with 1 partition and produce the same 9 keyed events. What does the consumer's arrival order look like now?
3. Find the topic's files on disk under `work/kafka-data/node1/`. What's in a partition folder?

## Key takeaways
- Topic = named stream; partitions = ordered logs spread across brokers; offsets = positions.
- Same key → same partition → per-key order. No order across partitions.
- Reading never deletes; you can seek and replay as long as data is retained.

Next: [03: Producers, consumers and consumer groups](03-producers-consumers-groups.md)

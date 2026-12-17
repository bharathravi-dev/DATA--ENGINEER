# 03: Producers, Consumers and Consumer Groups

> Producers write, consumers read, and **consumer groups** are how Kafka spreads the reading across many machines while making sure each event is handled by one of them. This lesson watches a group split partitions, rebalance when a member leaves, and build up lag.

## What you'll learn
- Producer basics: batching, `acks`, retries, delivery callbacks
- Consumer basics: poll loop, offsets, committing
- Consumer groups: partition assignment, rebalancing, multiple groups
- Lag: what it is and how to read it

**Lab:** [project/labs/lab_03_consumer_groups.py](project/labs/lab_03_consumer_groups.py) · output in [results/labs/lab_03_consumer_groups.txt](project/results/labs/lab_03_consumer_groups.txt)

---

## 1. Producers
```python
p = Producer({"bootstrap.servers": "localhost:9092", "acks": "all", "enable.idempotence": True,
              "linger.ms": 20, "partitioner": "murmur2_random"})
p.produce("foodrun.order-events", key="order-42", value=json.dumps(event), on_delivery=callback)
p.poll(0)      # serve delivery callbacks
p.flush()      # wait for everything before exiting
```
- `produce` is **asynchronous**: it adds to a local batch; a background thread sends batches per partition. `linger.ms` and `batch.size` trade a little latency for much better throughput; `compression.type` (lz4, zstd) shrinks batches.
- The delivery callback tells you the partition/offset or the error. Always `flush()` before exiting or you lose buffered messages.
- `acks`: `0` (fire and forget), `1` (leader wrote it), `all` (all in-sync replicas wrote it; lesson 04). Use `all` + idempotence for anything that matters (lesson 06).

## 2. Consumers
```python
c = Consumer({"bootstrap.servers": "...", "group.id": "lake-ingest", "auto.offset.reset": "earliest",
              "enable.auto.commit": False})
c.subscribe(["foodrun.order-events"])
while True:
    msg = c.poll(1.0)
    if msg is None or msg.error(): continue
    process(msg)
    c.commit(message=msg)          # "I've finished everything up to here"
```
- The consumer **pulls** in a loop. If it doesn't poll within `max.poll.interval.ms` (5 min default), the group assumes it's stuck and takes its partitions away.
- The **committed offset** is stored in Kafka (`__consumer_offsets`, a compacted topic) per group and partition. After a restart the consumer continues from it. `auto.offset.reset` applies only when no committed offset exists (`earliest` or `latest`).
- Auto-commit (default true in most clients) commits on a timer, regardless of whether you finished processing: easy, but it can lose or repeat messages on crashes (lesson 06). Pipelines usually commit manually after processing.

## 3. Consumer groups
```
group lab03-billing   worker-1: partitions [0, 1] -> 201 events
group lab03-billing   worker-2: partitions [2, 3] -> 192 events
group lab03-billing   worker-3: partitions [4, 5] -> 207 events
group lab03-billing   total 600 events (each event processed by exactly one member)
group lab03-analytics 1 member: 600 events (a separate group gets its own copy of the stream)
```
- Within a group, **each partition is assigned to exactly one member**. 6 partitions / 3 members = 2 each. A 7th member would sit idle: partitions cap parallelism.
- **Different groups are independent**: `lab03-analytics` read all 600 on its own, with its own offsets. That's pub/sub on top of the same data.
- Assignment strategies: range, round-robin, sticky, cooperative-sticky (incremental rebalances that don't stop everyone). Kafka 4.0's new consumer group protocol (KIP-848) moves assignment to the broker and makes rebalances incremental by default for Java clients ⚠️ VERIFY your client's support.

## 4. Rebalancing
```
while both are in the group: {'worker-A': [0, 1, 2], 'worker-B': [3, 4, 5]}
after worker-B left:        {'worker-A': [0, 1, 2, 3, 4, 5], 'worker-B': []}
events per member: {'worker-A': 292, 'worker-B': 308} | total 600, unique 600, re-processed 0
```
A member joining, leaving, crashing or being too slow to poll triggers a **rebalance**: partitions move. The new owner starts from the **last committed offset**, so anything processed but not yet committed is processed again. The lab commits every 50 messages **and in the `on_revoke` callback** (just before partitions are taken away), so nothing was processed twice. Without that, expect duplicates on every rebalance: design for at-least-once (lesson 06).

Frequent rebalances are a classic production problem: long processing per poll (raise `max.poll.interval.ms` or process faster), GC pauses, autoscaling churn, or deploys restarting all consumers at once. Static membership (`group.instance.id`) avoids rebalances on quick restarts.

## 5. Lag
```
            GROUP          TOPIC      PARTITION CURRENT-OFFSET LOG-END-OFFSET   LAG
  lab03-analytics foodrun.orders.lab03        0             98            150    52
  lab03-analytics foodrun.orders.lab03        1            103            153    50
  ...
```
**Lag = log end offset − committed offset**, per partition. A steady small lag is normal; **lag that keeps growing** means consumers can't keep up (add members up to the partition count, process faster, fix a hot partition). Lag is the #1 Kafka metric to alert on (Burrow, Kafka exporter + Prometheus, cloud consoles; Ch 20).

## Try it
1. Start 7 members in one group on the 6-partition topic. What does the 7th get?
2. Remove the commit in `on_revoke` and re-run section 2 a few times. Count the re-processed events.
3. Reset `lab03-analytics` to the beginning: `kafka-consumer-groups.sh --bootstrap-server localhost:9092 --group lab03-analytics --topic foodrun.orders.lab03 --reset-offsets --to-earliest --execute` (the group must be inactive). What's the lag now?

## Key takeaways
- Producers batch asynchronously; flush before exit; `acks=all` + idempotence for important data.
- In a group each partition has one owner; groups are independent copies of the stream.
- Rebalances move partitions; uncommitted work is redone, so commit deliberately and design idempotent processing.
- Watch lag; growing lag means consumers are too slow.

Next: [04: Replication, leaders and ISR](04-replication-leaders-isr.md)

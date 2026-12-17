# 07: Partition Keys and Ordering Guarantees

> Kafka's ordering promise is narrow: **per partition**. Keys are how you make "per partition" mean "per order" or "per customer". This lesson shows the hash, per-key ordering, what breaks when you add partitions, a hot key, and a client-compatibility trap.

## What you'll learn
- How a key maps to a partition, and why clients must agree on the hash
- What's ordered and what isn't
- Adding partitions remaps keys
- Choosing keys: ordering needs vs skew

**Lab:** [project/labs/lab_07_keys_and_ordering.py](project/labs/lab_07_keys_and_ordering.py) · output in [results/labs/lab_07_keys_and_ordering.txt](project/results/labs/lab_07_keys_and_ordering.txt)

---

## 1. The hash, and a trap
```
order-1   murmur2 (Java default) -> p4   crc32 (librdkafka default) -> p1   <- differs
order-2   murmur2 (Java default) -> p3   crc32 (librdkafka default) -> p3
order-3   murmur2 (Java default) -> p3   crc32 (librdkafka default) -> p5   <- differs
...
```
`partition = hash(key) mod partitions`. Java clients hash with **murmur2**; librdkafka-based clients (Python `confluent-kafka`, Go, .NET, C) default to **CRC32**. If a Java service and a Python service both write `order-1` to the same topic, its events land in different partitions and per-order ordering silently breaks. Set `partitioner=murmur2_random` in librdkafka clients that share topics with Java (this chapter's labs do).

## 2. Per-key ordering
```
40 orders; events of each order in the right sequence: 40/40
across partitions there is no global order: arrivals come in per-partition batches [3, 3, 3, ...]
```
Each order's CREATED → ACCEPTED → PICKED_UP → DELIVERED stayed in order because all four share a key. Requirements for ordering:
1. Same key → same partition.
2. The producer can't reorder on retry: `enable.idempotence=true` (keeps order with up to 5 in-flight requests), or `max.in.flight.requests.per.connection=1` without idempotence.
3. One consumer per partition processes sequentially (the group guarantees one owner; don't hand messages to a thread pool without keeping per-key order).

## 3. Adding partitions moves keys
```
6 -> 8 partitions: 4/8 keys now go to a different partition: ['order-1', 'order-3', 'order-5', 'order-6']
```
After the change, new events for `order-1` go to a new partition while its older events sit in the old one; a consumer can read them in the wrong order. Options: size partitions with headroom from the start, add partitions only for keyless or order-insensitive topics, or create a new topic and migrate consumers at a clean cut-over.

## 4. Hot keys
```
events per partition: {0: 552, 1: 492, 2: 420, 3: 3540, 4: 456, 5: 540}
```
Half the events came from `restaurant-1`, so one partition got 59% of the data. Its consumer lags while others idle, and adding consumers doesn't help (one partition = one consumer). Same problem as Spark skew (Ch 11).

## 5. Choosing a key
| Key | Ordering you get | Skew risk |
|---|---|---|
| `order_id` | Each order's lifecycle | Low (many orders) |
| `customer_id` | All of a customer's actions | Low–medium |
| `restaurant_id` | All orders of a restaurant | High (big chains) |
| none | None | None (spread evenly) |
| `restaurant_id + bucket(0..N)` | Per bucket only | Low; ordering per restaurant lost |

Rule: pick the **narrowest entity whose events must be ordered**. For FoodRun order events that's `order_id`, which is what the mini project uses. If an aggregate per restaurant is needed, compute it downstream (Ch 14 windowed aggregations) instead of keying by restaurant.

## Try it
1. Re-run section 2 with `max.in.flight.requests.per.connection=5` and idempotence off. Does ordering still hold on a healthy local cluster? Why could it break in production?
2. Change the hot key to use `f"restaurant-1-{i % 4}"`. What does the partition distribution look like?
3. Which key would you use for: payment events; GPS pings from delivery riders; menu price changes?

## Key takeaways
- Ordering is per partition; keys map entities to partitions.
- Java and librdkafka clients hash differently by default: align them with `murmur2_random`.
- Adding partitions remaps keys; hot keys create hot partitions. Key by the narrowest entity that needs ordering.

Next: [08: Schema Registry, Avro and Protobuf](08-schema-registry-avro-protobuf.md)

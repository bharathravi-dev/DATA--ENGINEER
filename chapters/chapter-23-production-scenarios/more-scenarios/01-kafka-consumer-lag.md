# More Scenarios 01: Kafka Consumer Lag Keeps Growing

> "The orders stream is 40 minutes behind and getting worse. We added consumers and nothing changed." Lag questions test whether you know how Kafka parallelism works.

**Lab:** [../project/labs/more_01_kafka_consumer_lag.py](../project/labs/more_01_kafka_consumer_lag.py) · output [../project/results/more/more_01_kafka_consumer_lag.txt](../project/results/more/more_01_kafka_consumer_lag.txt)

---

## 1. The reproduction
12 partitions, one consumer handles 1,500 records/s, total input 7,000 records/s, but one hot key (a big chain) sends 2,600/s to partition 3:
```
consumers= 3: total lag  7,062,909  worst partition 3 lag 4,173,795
consumers= 6: total lag  3,375,641  worst partition 3 lag 3,329,599
consumers=12: total lag  1,979,880  worst partition 3 lag 1,979,880
consumers=24: total lag  1,980,288  worst partition 3 lag 1,980,288  (consumers beyond 12 sit idle)
```
More consumers fixed the cold partitions; the hot one is limited by a single consumer, and consumers beyond the partition count do nothing.

## 2. The answer
- **Clarify:** lag on all partitions or a few? Since when? Did input volume, a deploy, or a downstream system change?
- **Contain:** tell consumers of the data (dashboards, alerts) it is delayed; if a downstream DB is the bottleneck, protect it.
- **Diagnose:** lag per partition (`kafka-consumer-groups --describe`, Burrow, cloud metrics); processing time per record; rebalances in consumer logs; GC pauses; slow sink (DB writes, API calls).
- **Fix:** if all partitions lag: scale consumers up to the partition count, then add partitions (plan it: key ordering changes). If one partition lags: hot key; speed up processing (batch sink writes) or re-key with a salt. If rebalances loop: raise `max.poll.interval.ms`, reduce `max.poll.records`, use cooperative rebalancing.
- **Prevent:** alert on lag **in time** (seconds behind) as well as offsets; capacity test with peak load; key design reviewed for skew.

## 3. Follow-ups
- *"How long to catch up?"* backlog ÷ (consume rate − produce rate). Lab: 5M records at 1,400/s spare ≈ 60 minutes.
- *"Will salting break ordering?"* Ordering holds only per salted key; fine for aggregates, not for per-order state machines.
- *"Consumer keeps rebalancing."* Processing a poll batch takes longer than `max.poll.interval.ms`; the group thinks it died.

## Check yourself
1. Why did 24 consumers do no better than 12?
2. How do you compute catch-up time?
3. Two fixes for a hot partition, and the cost of each.

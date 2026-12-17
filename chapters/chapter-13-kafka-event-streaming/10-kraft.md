# 10: KRaft: Kafka Without ZooKeeper

> For a decade Kafka needed a separate ZooKeeper cluster for metadata. **KRaft** (Kafka Raft) moved metadata into Kafka itself; Kafka 4.0 (March 2025) removed ZooKeeper entirely. The local cluster in this chapter is KRaft; this lesson looks at its quorum and kills the active controller.

## What you'll learn
- What the controller does and what metadata is
- The KRaft quorum: voters, leader, epochs, the metadata log
- Failover, and why it's faster than ZooKeeper mode
- Combined vs dedicated controllers; migration in one paragraph

**Lab:** [project/labs/lab_10_kraft.py](project/labs/lab_10_kraft.py) · output in [results/labs/lab_10_kraft.txt](project/results/labs/lab_10_kraft.txt)

---

## 1. The controller's job
Cluster **metadata**: which brokers are alive, which topics/partitions exist, who leads each partition, the ISR, configs, ACLs. The active **controller** decides leader elections when brokers fail, creates topics, and tells brokers about changes.

## 2. The quorum
```
ClusterId       sRu6rRo_S3WEbv8WRTzQyw
LeaderId        1
LeaderEpoch     7
HighWatermark   3180
MaxFollowerLag  0
voters          ['1', '2', '3']  (3 controllers: the quorum survives 1 failure; 5 would survive 2)
```
```
NodeId  DirectoryId  LogEndOffset  Lag  ...  Status
1       ...          3184          0         Leader
2       ...          3184          0         Follower
3       ...          3184          0         Follower
```
Metadata is an event log (`__cluster_metadata`) replicated among controller **voters** with the Raft protocol. The **leader** is the active controller; a change is committed when a majority has it. Brokers replay the log to keep a local copy of metadata. The **epoch** increases with every leader change, so stale leaders are ignored.

## 3. Failover
```
new leader: node 2, epoch 7 -> 8
creating a topic still works (metadata changes need a quorum: 2 of 3 controllers)
...
leader stays node 2; MaxFollowerLag 0
```
The followers already have the whole metadata log in memory, so a new leader takes over in seconds. In ZooKeeper mode a new controller had to **load all metadata from ZooKeeper**, which took minutes on clusters with hundreds of thousands of partitions. With 2 of 3 voters down (lesson 04 step 3) there is no majority: no new elections or topic changes until one returns.

## 4. Deployment shapes
| | Combined mode | Dedicated controllers |
|---|---|---|
| What | Each node is broker + controller (`process.roles=broker,controller`) | 3 or 5 small controller-only nodes + any number of brokers |
| Use | Dev, small clusters (this chapter) | Production |
| Why | Fewer processes | Controllers isolated from broker load; brokers scale independently |

Voters: 3 tolerates 1 failure, 5 tolerates 2. Never an even number (4 tolerates only 1, like 3).

## 5. Migration and interview points
- Clusters on ZooKeeper had to migrate to KRaft on a 3.x bridge release (3.9 is the last with ZooKeeper support) before upgrading to 4.x ⚠️ VERIFY current upgrade docs.
- Benefits: one system to deploy, secure and monitor; faster failover; far more partitions per cluster; simpler client story (clients never talked to ZooKeeper anyway since 2.x).
- `kafka-metadata-quorum.sh describe --status/--replication` is the health check.

## Try it
1. Stop two nodes and try to create a topic. What error do you get, and after how long?
2. Read `work/kafka-data/node1.properties`: find the three settings that make a node a KRaft controller.
3. Explain in two sentences why 3 voters and 5 voters are common, but 4 isn't.

## Key takeaways
- KRaft stores metadata in a Raft-replicated log inside Kafka; ZooKeeper is gone in Kafka 4.x.
- A majority of controller voters is needed for metadata changes; failover takes seconds.
- Production runs dedicated controllers (3 or 5); combined mode is for dev.

Next: [11: Managed alternatives](11-managed-alternatives.md)

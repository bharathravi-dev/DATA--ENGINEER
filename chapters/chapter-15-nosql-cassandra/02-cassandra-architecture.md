# 02: Cassandra Architecture: Ring, Partition Key, Clustering Key ⭐

> Cassandra has no primary node. Every node is equal, data is spread around a hash ring by partition key, and each partition is copied to several nodes. Understanding this one picture explains its strengths (writes, availability, scale) and its rules (query by partition key only).

## What you'll learn
- The token ring, vnodes and replication
- Partition key vs clustering key, and what "a partition" is physically
- The write path (commit log, memtable, SSTables, compaction) and read path
- Upserts, write timestamps and tombstones

**Lab:** [project/labs/lab_02_cassandra_architecture.py](project/labs/lab_02_cassandra_architecture.py) · output [results/labs/lab_02_cassandra_architecture.txt](project/results/labs/lab_02_cassandra_architecture.txt) · runs on a real 3-node Cassandra 5.0 cluster started by [project/cassandra/start_cluster.sh](project/cassandra/start_cluster.sh)

---

## 1. The ring
```
UN  127.0.0.3  ...  16 tokens       UN = Up, Normal
UN  127.0.0.2  ...  16 tokens
UN  127.0.0.1  ...  16 tokens
48 token ranges in the ring; first five (node, token):
  127.0.0.1    -8975603789776929535
  127.0.0.3    -8565898093303145084
  127.0.0.2    -8314908665240017435 ...
```
- The **partitioner** (Murmur3) hashes the partition key to a 64-bit **token**. Each node owns ranges of tokens.
- **vnodes**: each node holds many small ranges (here 16; default `num_tokens: 16` since Cassandra 4.0), so adding a node takes a little from everyone.
- **Gossip**: nodes exchange state every second; any node knows who owns what. A client can connect to any node; that node becomes the **coordinator** for the request. Token-aware drivers send the request straight to a replica.

## 2. Replication
```
keyspace RF 2:
  customer_id=1  token=-4069959284402364209  replicas=['127.0.0.2', '127.0.0.3']
  customer_id=3  token= 9010454139840013625  replicas=['127.0.0.1', '127.0.0.3']
```
`CREATE KEYSPACE k WITH replication = {'class': 'NetworkTopologyStrategy', 'dc1': 3, 'dc2': 3}`: RF per data center (use `NetworkTopologyStrategy` in production; the labs use `SimpleStrategy` on one machine). The first replica is the node owning the token; the others follow around the ring (in different racks with NTS).

## 3. Primary key = partition key + clustering columns
```sql
CREATE TABLE orders_by_customer (
  customer_id int, order_time timestamp, order_id int, restaurant text, amount decimal,
  PRIMARY KEY ((customer_id), order_time, order_id)       -- (partition key), clustering columns
) WITH CLUSTERING ORDER BY (order_time DESC, order_id ASC);
```
| | Partition key | Clustering columns |
|---|---|---|
| Decides | **Which nodes** store the row | **Sort order** of rows inside the partition |
| Query rule | Must be given with `=` (all columns of it) | Can be filtered by range, left to right |
| Lab | `customer_id` → replicas | rows of customer 2 come back newest first; `order_time >= ...` is a contiguous slice |

A **partition** is all rows with the same partition key, stored together, sorted. Reading one partition is one seek on each replica: that's the fast path. Composite partition keys: `PRIMARY KEY ((restaurant_id, day), order_time)`.

## 4. Write path and read path
```
write -> commit log (append, durability) + memtable (in memory, sorted) -> ack
         memtable full -> flush to an immutable SSTable on disk
         compaction merges SSTables in the background (and drops overwritten/expired data)
read  -> memtable + SSTables (bloom filters skip SSTables without the partition; partition index; merge by timestamp)
```
Lab: three write+flush rounds gave nodes 2–3 SSTables each; `nodetool compact` merged them into 1. Writes never read first and never modify files in place, which is why Cassandra handles very high write rates. Reads may touch several SSTables, so compaction strategy matters: STCS (write-heavy), LCS (read-heavy), TWCS (time series with TTL), and in 5.0 **UCS** (unified, adaptive) ⚠️ VERIFY current default.

## 5. Upserts, timestamps, tombstones
```
same primary key inserted again -> one row: 'Dosa Corner (renamed)', amount 99, writetime 1797318440034268
rows in partition 2: 4 (still 4)
```
- `INSERT` and `UPDATE` are both upserts. No "duplicate key" error.
- Each cell carries a write timestamp; on conflict the latest timestamp wins (**last write wins**). Clock skew between clients can lose writes: keep NTP healthy, or use LWT (lesson 04) where order matters.
- `DELETE` and TTL expiry write **tombstones**, removed only after `gc_grace_seconds` (10 days) at compaction. Many tombstones in a partition slow reads (warnings at 1,000, failure at 100,000 scanned by default): avoid queue-like delete patterns.

## 6. Interview answer
> "Cassandra is a masterless ring. The partition key is hashed to a token that decides which nodes hold the partition, and it's replicated to RF nodes. Clustering columns sort rows inside the partition. Writes go to a commit log and memtable and are flushed to immutable SSTables merged by compaction, so writes are cheap; conflicts resolve by timestamp. Queries must name the partition key, which is why you model tables per query."

---

**Next:** [03: Query-first Data Modeling](03-query-first-data-modeling.md)

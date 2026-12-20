# 04: Consistency Levels ⭐⭐

> Cassandra lets each request choose how many replicas must answer: fast and available, or strongly consistent. This lesson stops nodes in a real 3-node cluster to show which levels survive, produces an actual stale read, and watches read repair fix it.

## What you'll learn
- ONE, TWO, QUORUM, ALL, LOCAL_QUORUM, EACH_QUORUM, SERIAL
- The R + W > RF rule for strong consistency
- Hinted handoff, read repair and anti-entropy repair
- Lightweight transactions (Paxos) for compare-and-set

**Lab:** [project/labs/lab_04_consistency_levels.py](project/labs/lab_04_consistency_levels.py) · output [results/labs/lab_04_consistency_levels.txt](project/results/labs/lab_04_consistency_levels.txt) · needs `./cassandra/start_cluster.sh 3`

---

## 1. The levels
| Level | Replicas that must answer (RF 3) | Notes |
|---|---|---|
| `ONE` / `TWO` / `THREE` | 1 / 2 / 3 | Fastest, most available |
| `QUORUM` | ⌊RF/2⌋ + 1 = 2 | Across all data centers |
| `LOCAL_QUORUM` | Quorum in the coordinator's DC | **The usual production choice** |
| `EACH_QUORUM` | Quorum in every DC (writes) | Cross-DC latency on every write |
| `ALL` | 3 | One down replica fails the request |
| `ANY` | Any node, even just a hint (writes only) | Can "succeed" with no replica written |
| `SERIAL` / `LOCAL_SERIAL` | Paxos | For lightweight transactions |

Writes are always **sent** to all live replicas; the level only decides how many acknowledgements to wait for.

## 2. Lab: nodes down
```
3 of 3 nodes up   ONE ok, TWO ok, QUORUM ok, ALL ok
2 of 3 up         ONE ok, TWO ok, QUORUM ok, ALL Unavailable
1 of 3 up         ONE ok, TWO Unavailable, QUORUM Unavailable, ALL Unavailable
```
`Unavailable` means the coordinator knew too few replicas were alive and refused without trying. (`WriteTimeout`/`ReadTimeout` means it tried and replicas didn't answer in time: the write may still have applied.) With RF 3 and QUORUM you tolerate **one** node down per partition.

## 3. Lab: a real stale read, then read repair
```
all 3 up: balance 800 written at ALL
node 3 down: UPDATE balance = 950 at ONE (nodes 1 and 2 get it; hints off, so node 3 never will)
node 3 back, nodes 1 and 2 down: read at ONE -> balance=800 note='v1'   STALE
all up, read at QUORUM via node 3 -> balance=950 note='v2'   newest timestamp wins
nodes 1 and 2 down again, read at ONE from node 3 -> balance=950   (read repair fixed node 3)
```
- **Strong consistency rule: R + W > RF.** QUORUM write (2) + QUORUM read (2) = 4 > 3, so every read set overlaps the latest write set in at least one replica, and the newest timestamp wins. ONE + ONE = 2 is eventually consistent: you can read old data, as shown.
- **Hinted handoff**: when a replica is down, the coordinator stores a hint and replays it when the node returns (within `max_hint_window`, 3 h default). The lab turned it off (`nodetool disablehandoff`) to force staleness; the mini project leaves it on and the restarted node catches up.
- **Read repair**: when a QUORUM/ALL read sees replicas disagree, it writes the newest value back (blocking read repair) before answering.
- **Anti-entropy repair**: `nodetool repair` compares Merkle trees and syncs everything. Run it on every node at least once every `gc_grace_seconds` (10 days), or deleted data can come back ("zombie" rows from a replica that missed the tombstone). Tools: Cassandra Reaper, or incremental repair.

## 4. Lightweight transactions (LWT)
```
customer 1 claims WELCOME50: applied=True; customer 2 tries the same: applied=False, existing owner=1
redeem (IF uses_left = 1): first applied=True, second applied=False (uses_left now 0)
latency: plain write 6.3 ms vs LWT 24.5 ms (Paxos needs ~4 round trips)
```
`INSERT ... IF NOT EXISTS` and `UPDATE ... IF col = x` run Paxos among replicas: linearizable compare-and-set for one partition. Use it for uniqueness (usernames, coupon claims) and state transitions, not for every write. (Cassandra 5.0 improved Paxos (v2); 5.x adds ACID transactions via Accord ⚠️ VERIFY version.)

## 5. Choosing
| Need | Write | Read |
|---|---|---|
| Typical app, single region | LOCAL_QUORUM | LOCAL_QUORUM |
| Metrics, GPS points where a few stale reads are fine | ONE / LOCAL_ONE | ONE |
| Read-your-writes at the lowest read latency | ALL (rare) | ONE |
| Uniqueness / compare-and-set | LWT (SERIAL) | SERIAL for reading the latest committed |

## 6. Interview answer
> "Consistency is per request. With RF 3, LOCAL_QUORUM writes and reads give strong consistency because R plus W is greater than RF and they always overlap, while tolerating one replica down. ONE is faster but can return stale data. Hinted handoff and read repair fix replicas during normal operation, and regular nodetool repair within gc_grace_seconds is required. For compare-and-set I use lightweight transactions, which are about four times slower."

---

**Next:** [05: MongoDB and Redis Basics](05-mongodb-redis-basics.md)

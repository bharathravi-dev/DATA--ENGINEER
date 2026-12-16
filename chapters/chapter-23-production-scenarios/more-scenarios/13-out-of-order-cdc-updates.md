# More Scenarios 13: Out-of-Order CDC Updates Overwrote Newer Data

> "Some delivered orders show as picked up." Change events arrived out of order and the upsert applied the older one last.

**Lab:** [../project/labs/more_13_out_of_order_cdc.py](../project/labs/more_13_out_of_order_cdc.py) · output [../project/results/more/more_13_out_of_order_cdc.txt](../project/results/more/more_13_out_of_order_cdc.txt)

---

## 1. The reproduction
```
arrival order (last write wins) : orders not showing 'delivered': 113
by LSN (newer wins)             : orders not showing 'delivered': 0
```
3% of events were delayed a little (retries, multiple partitions, parallel consumers). Applying in arrival order lets a stale `picked_up` overwrite `delivered`.

## 2. The answer
- **Diagnose:** compare target rows with the source; look at the sequence column (LSN, SCN, binlog position) or `updated_at` of the applied events.
- **Fix:** re-apply the affected keys from the CDC log with a sequence guard.
- **Prevent:** keep the source sequence on every row and upsert only if newer: `MERGE ... WHEN MATCHED AND s.lsn > t.lsn THEN UPDATE`; dedupe a micro-batch to the latest event per key before merging; key Kafka topics by primary key so a key's events stay ordered within one partition; Paimon/Hudi `sequence.field` options do this for you (Ch 35).

## Check yourself
1. Why isn't `updated_at` alone always safe? (Clock skew, same-millisecond updates: add a tie-breaker.)
2. What must happen inside one micro-batch before the MERGE?
3. How does Kafka keying help?

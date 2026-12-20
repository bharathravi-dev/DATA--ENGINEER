# 04: Keyed State and Timers

> State is what makes stream processing useful: deduplication, sessions, fraud rules, "has this order been delivered yet?". Flink keeps state **per key**, checkpoints it, and lets you set **timers** that fire in event time. A `KeyedProcessFunction` is the most powerful tool in the DataStream API.

**Code:** [project/labs/lab_04_state_and_timers.py](project/labs/lab_04_state_and_timers.py) · **Output:** [results/lab_04_state_and_timers.txt](project/results/lab_04_state_and_timers.txt)

---

## 1. The lab
```
1) 1049 events; duplicates dropped by MapState: 19 (Python: 19) -> True
2) SLA alerts (not delivered or cancelled within 45 min of being placed): 24; same orders as Python: True
   9 never delivered (stuck after pickup), 15 delivered late
   alert raised with status: {'delivered late': 3, 'picked_up': 21}
     order 70030: placed 13:35, alert at 14:20, delivered 14:22 (47 min)
3) every state has TTL 3 h (OnCreateAndWrite, NeverReturnExpired)
```
The split between `delivered late` and `picked_up` can change between runs; the set of 24 orders doesn't. The next section explains why.

## 2. The function
```python
class OrderWatch(KeyedProcessFunction):                      # keyed by order_id
    def open(self, ctx):
        self.seen  = ctx.get_map_state(MapStateDescriptor("seen_types", Types.STRING(), Types.BOOLEAN()))
        self.last  = ctx.get_state(ValueStateDescriptor("last_status", Types.STRING()))
        self.timer = ctx.get_state(ValueStateDescriptor("timer_ms", Types.LONG()))

    def process_element(self, e, ctx):
        if self.seen.contains(e.type):                       # 1. dedup
            return
        self.seen.put(e.type, True); self.last.update(e.type)
        if e.type == "placed":                               # 2. SLA timer
            due = e.ts_ms + 45 * 60_000
            ctx.timer_service().register_event_time_timer(due); self.timer.update(due)
        elif e.type in ("delivered", "cancelled") and self.timer.value():
            due = self.timer.value()
            ctx.timer_service().delete_event_time_timer(due); self.timer.clear()
            if e.ts_ms > due:                                # deadline passed before the watermark got there
                yield "alert", e.order_id, f"{e.type} late"

    def on_timer(self, ts, ctx):                             # watermark passed placed + 45 min
        yield "alert", ctx.get_current_key(), self.last.value()
```
**Why the extra check:** an event-time timer fires when the *watermark* passes it, and watermarks advance periodically (every 200 ms by default), not with every record. In a fast replay, a `delivered` event 16 seconds after the deadline was processed before the watermark reached the deadline, so the timer never fired. The first version of this lab missed 3 alerts that way. Judge business rules by event time in the data, and treat timers as the trigger for "nothing arrived".

## 3. State types
| State | Holds | Example |
|---|---|---|
| `ValueState` | One value per key | Last status, timer timestamp |
| `ListState` | A list per key | Events in a session |
| `MapState` | A map per key, each entry read/written alone | Seen event types, per-item counts |
| `ReducingState` / `AggregatingState` | A running aggregate | Sum, average |
| Broadcast state | Same map on every subtask | Fraud rules pushed from a control topic |
| Operator state | Per subtask, not per key | Kafka offsets in sources |

## 4. Timers
- **Event-time timers** fire when the watermark passes them: SLA checks, session timeouts, "no heartbeat for 5 minutes".
- **Processing-time timers** fire on the wall clock: flush every 30 s regardless of data.
- Timers are per key and deduplicated (registering the same timestamp twice gives one timer); they are checkpointed with state.

## 5. Keeping state bounded
State grows with the number of keys. For FoodRun: 352 orders here, 3 million a day in production.
- **Clear state** when a key is done (delivered, cancelled).
- **State TTL** as a safety net: `StateTtlConfig.new_builder(Time.hours(3))` expires entries not written for 3 hours, so orders that never finish don't stay forever. In SQL: `table.exec.state.ttl` (or per-operator TTL hints).
- Choose keys with bounded lifetimes (order_id) over unbounded ones (customer_id forever) where you can.

## 6. State backends
| Backend | Where state lives | Fits |
|---|---|---|
| HashMap (heap) | JVM heap | Small state, lowest latency |
| **RocksDB** (embedded) | Local disk, with memory cache | Large state (default choice for production); incremental checkpoints |
| **ForSt** (Flink 2.0+, disaggregated) | Remote object storage with local cache | Very large state, fast rescaling and recovery; still maturing (not offered on AWS MSF 2.2) |

Lab 05's cluster uses RocksDB.

## Check yourself
1. Why did the first version of this lab miss 3 alerts, and what does the fix rely on?
2. Which state type for "the last 20 GPS points of each rider"?
3. A job's state grows 2 GB a day and never shrinks. What do you check first?

---

**Next:** [05: Checkpoints, Savepoints and Exactly-Once](05-checkpoints-savepoints-exactly-once.md)

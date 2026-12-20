# 10: Broadcast Variables and Accumulators

> Spark functions run on executors, far from the driver. Two **shared variables** bridge the gap: **broadcast variables** send read-only data (a lookup table) to every executor once, and **accumulators** let tasks add to a counter the driver can read. The lab uses both, and shows the accumulator trap that gives wrong counts.

## What you'll learn
- Closures: how a local variable gets shipped with every task
- Broadcast variables: when and how; size limits
- Accumulators: counting bad rows; why they're only reliable in actions
- The double-count trap (real output: 4,000 instead of 2,000)
- The DataFrame equivalents: broadcast joins, metrics

**Lab:** [project/labs/lab_10_broadcast_accumulators.py](project/labs/lab_10_broadcast_accumulators.py) · output in [results/labs/lab_10_broadcast_accumulators.txt](project/results/labs/lab_10_broadcast_accumulators.txt)

---

## 1. Closures and broadcast

When you use a driver variable inside a lambda, Spark **serialises it with the function** and sends it with every task:

```python
lookup = {1: "Biryani Junction", 2: "Udupi Upahar", ...}       # on the driver
orders.map(lambda r: (lookup[r[4]], r[9]))                      # lookup shipped inside EVERY task
```

Fine for 6 restaurants. For a 200 MB product catalogue and 2,000 tasks, that's 400 GB of network traffic. A **broadcast variable** is sent **once per executor** (using an efficient peer-to-peer protocol) and cached there:

```python
b_lookup = sc.broadcast(lookup)
named = orders.map(lambda r: (b_lookup.value[r[4]], r[9]))
```

```
== 1. Broadcast a lookup table ==
    first 3: [('Udupi Upahar', 138), ('Udupi Upahar', 125), ('Udupi Upahar', 388)]
    revenue by restaurant: [('Slice Street', 12621839), ('Biryani Junction', 11378991), ('Punjab Dhaba', 7452626)]
```

Rules:
- Read-only on executors. Changing `b_lookup.value` on an executor does nothing elsewhere.
- Must fit in executor (and driver) memory. Tens to a few hundred MB at most.
- `b_lookup.unpersist()` / `destroy()` when done.

**DataFrame equivalent:** a **broadcast hash join**. `orders.join(F.broadcast(restaurants), "restaurant_id")`, or automatic when a side is under `spark.sql.autoBroadcastJoinThreshold` (10 MB by default). This removes the shuffle of the big table (lesson 05, query 3). Ch 11 goes deep.

---

## 2. Accumulators

Tasks can't change driver variables (they get copies). An **accumulator** is a variable tasks can only **add** to, and only the driver can read:

```python
bad = sc.accumulator(0)
def parse(line):
    try:
        a, b = line.split(",")
        return [(int(a), int(b))]
    except ValueError:
        bad.add(1)
        return []
good = raw.flatMap(parse)
good.count()
print(bad.value)
```

```
== 2. Accumulator for bad rows ==
    good rows: 3000 | bad rows counted by accumulator: 2000
```

---

## 3. The trap: transformations can run more than once

```
== 3. The trap: two actions, no cache ==
    after 2 actions without cache: bad2 = 4000 (expected 2000: counted twice)
    after 2 actions WITH cache   : bad3 = 2000
```

The accumulator is updated inside a **transformation** (`flatMap`). Each action re-runs the transformation (lesson 04), so the bad rows were counted twice. The same happens when a task is **retried** after a failure or run speculatively.

Spark's guarantee: updates made inside **actions** (`foreach`) are applied exactly once per task; updates inside **transformations** may be applied more than once. So:
- Use accumulators for **debugging and rough metrics**, not for business logic.
- If you need a reliable count of bad rows, **write them out** (a quarantine table, Ch 6 lesson 17) and count that.
- Cache the RDD/DataFrame if you must read an accumulator after several actions.

In DataFrame code, prefer explicit counts or `df.observe(...)` (Spark 3.3+: named metrics computed as a side effect of an action). ⚠️ VERIFY `observe` support on your platform.

---

## Try it
1. Run the lab. In section 1, replace `b_lookup.value[r[4]]` with `lookup[r[4]]`. Does it still work? What changes on a real cluster with 1,000 tasks and a 100 MB dict?
2. A job uses an accumulator to count orders over ₹1,000 inside a `map`, then calls `count()` and `saveAsTextFile()`. The report says 2× the true number. Explain and fix.
3. Rewrite lab 10's section 1 with DataFrames and `F.broadcast`. Check the plan for `BroadcastHashJoin`.

Solutions: [14-solutions.md](14-solutions.md#10-broadcast-and-accumulators).

---

**Next:** [11: Why DataFrames Are Preferred Over RDDs](11-why-dataframes-over-rdds.md)

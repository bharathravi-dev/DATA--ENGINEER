# 05: Detecting Data Skew ⭐⭐

> Skew is when one key has far more rows than the others, so the task that gets that key does most of the work while the other cores wait. It's the most common reason a job "hangs at 199/200 tasks". This lesson shows what skew looks like in data and in the Spark UI, with real numbers.

## What you'll learn
- Where skew comes from in real data
- Finding hot keys with a `groupBy().count()`
- The UI signature: max task time ≫ median, one huge shuffle read
- Which operations suffer (joins, windows, `collect_list`) and which don't (most aggregations)

**Lab:** [project/labs/lab_05_skew.py](project/labs/lab_05_skew.py) · output in [results/labs/lab_05_skew.txt](project/results/labs/lab_05_skew.txt)

---

## 1. Where skew comes from
- **Popular entities**: one restaurant chain, one celebrity account, one big customer.
- **Default values**: `NULL`, `0`, `"unknown"`, `-1` used as a key (often the worst offender: millions of "unknown" rows join together).
- **Time**: a sale day, Black Friday, a bot.
- **Bad joins**: a dimension with duplicate keys.

The lab's data: 4M orders where **60% belong to restaurant 1** (a "chain").

## 2. Find the hot keys
```python
o.groupBy("restaurant_id").count().orderBy(F.desc("count")).limit(3)
```
```
restaurant    1:   2399128 orders (60.0%)
restaurant  397:      4175 orders (0.1%)
restaurant  895:      4170 orders (0.1%)
```
Cheap and decisive. For a big table, `sample(0.01)` first. Always check NULL keys separately.

## 3. The UI signature
Join the skewed orders to a menu (20 items per restaurant) with a sort-merge join:
```
skewed SMJ (AQE off)   3.13s | stages 4 | tasks 37 | shuffle 37.3 MB | slowest stage: 16 tasks, median 0.09s, max 1.64s
```
**Median task 0.09 s, max 1.64 s: 18×.** In the Stages tab → task summary metrics, you'd see the max column far from the 75th percentile, and the max task's **shuffle read size** far larger than the others. The event timeline shows one long bar with every other core idle.

| Signal | Skew | Not skew |
|---|---|---|
| Max task time ≫ median, others idle | ✔ | |
| Max task also has max shuffle read / records | ✔ | Slow node or GC if not |
| Same slow task index every run | ✔ (same key → same partition) | |
| Spill only on that task | ✔ | |

## 4. What suffers
- **Sort-merge and shuffle-hash joins**: all rows of a key go to one partition on both sides.
- **Window functions** with `partitionBy(hot_key)`.
- **`collect_list` / `groupByKey` / `applyInPandas`**: everything for a key in one task's memory.
- **`partitionBy(hot_key)` writes**: one huge file.

What mostly *doesn't*: `groupBy().sum/count/avg`. Partial aggregation shrinks each key to one row per partition before the shuffle, so a hot key sends 4 partial rows, not 2.4 million. (Our first experiment confirmed it: a skewed `groupBy(restaurant_id).sum()` was no slower than an unskewed one.)

## 5. A gotcha found while building the lab
The first version of this experiment carried only the join key through the shuffle. A column that is `1` for 2.4 million rows **compresses to almost nothing**, so the skewed partition was small in *bytes*, AQE (which decides by bytes) didn't treat it as skewed, and the skew barely showed in shuffle sizes even though one task still processed 60% of the rows. Real rows carry many columns and don't compress like that. Lesson: look at **records** and **task time**, not just bytes.

## Try it
1. Count orders per `customer_id` in the skewed data. Is that key skewed too?
2. Run the skewed SMJ with `input()` before stopping and find the slow task in the UI. What's its shuffle read vs the median?
3. Add 500,000 orders with `restaurant_id = NULL`. What happens in an inner join? In a left join?

## Key takeaways
- Skew = one key, one partition, one task doing most of the work.
- Detect with a key count and with max ≫ median task time in the UI.
- Joins, windows and collect-style operations suffer; partial aggregations mostly don't.
- Judge by records and time; compression can hide skew in bytes.

Next: [06: Fixing skew: salting, AQE, broadcast](06-fixing-skew-salting-aqe.md)

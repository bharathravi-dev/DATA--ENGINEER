# 08: Stream-static and Stream-stream Joins

> Orders need restaurant names (a dimension table); orders need to be matched with deliveries (another stream). The two join types behave very differently, and the stream-stream one is a classic interview trap: without watermarks its state grows forever.

## What you'll learn
- Stream-static joins and what happens when the dimension changes
- Stream-stream joins with watermarks and a time-range condition
- Outer joins: when an unmatched row is emitted

**Lab:** [project/labs/lab_08_stream_joins.py](project/labs/lab_08_stream_joins.py) · output in [results/labs/lab_08_stream_joins.txt](project/results/labs/lab_08_stream_joins.txt)

---

## 1. Stream-static: enrich orders with restaurants
```
batch 1: [(1, 'Dosa Corner'), (2, 'Biryani House'), (3, None)]
after adding restaurant 3 and order 4: [..., (3, None), (4, 'Pizza Planet')]
```
- Stateless: each micro-batch joins its new rows against the static side. With a Delta table as the static side, each batch reads the **latest version**, so order 4 saw the new restaurant.
- Already-written results are **never revisited**: order 3 stays `None`. If dimensions can arrive after facts, either (a) left join and fix later with a batch MERGE, (b) hold unmatched facts and retry, or (c) use a stream-stream join.
- Supported: inner, and left outer with the stream on the left.

## 2. Stream-stream: orders × deliveries within 60 minutes
```python
o = orders.withWatermark("order_time", "30 minutes")
d = deliveries.withWatermark("delivered_time", "30 minutes")
o.join(d, F.expr("""o.order_id = d.order_id AND
                    d.delivered_time BETWEEN o.order_time AND o.order_time + INTERVAL 60 MINUTES"""), "left")
```
```
run 1: [(1, 'rd-7', '10:00', '10:35')]
run 2 (later events move the watermark to 12:30, the minimum of both streams):
  [(1, 'rd-7', ...), (2, None, '10:01', None), (3, None, ...), (4, None, ...), (99, 'rd-1', '13:00', '13:20')]
```
- Both sides are buffered in state, because a match can come later from either side.
- **Watermarks + a time-range condition** let Spark drop old rows from state: an order older than (watermark − 60 min) can't match any future delivery.
- Outer joins emit the unmatched row (with NULLs) only when the watermark guarantees no match can still arrive: that's why orders 2, 3, 4 appeared in run 2, not run 1.
- Global watermark = **minimum** of the two streams: one quiet stream delays all outer results.

| | Stream-static | Stream-stream |
|---|---|---|
| State | None | Both sides buffered |
| Needs watermark | No | Yes, plus time bound (required for outer joins, strongly advised for inner) |
| Late dimension rows | Missed | Matched if within bounds |

## 3. Interview answer
> "Stream-static joins are stateless: each batch looks up the current dimension, but old results aren't updated if the dimension changes. Stream-stream joins buffer both sides in state; I add watermarks on both and a time-range condition so Spark can expire state, and outer-join NULL rows only appear after the watermark passes."

---

**Next:** [09: `foreachBatch`: MERGE a Stream into Delta](09-foreachbatch-merge.md)

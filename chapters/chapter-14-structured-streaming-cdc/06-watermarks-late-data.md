# 06: Watermarking and Late Data ⭐⭐

> Events arrive late: a rider's phone was offline, a partition lagged, a producer retried. A watermark is Spark's answer to "how long do I wait for late events before I call a window final and forget its state?" This is the most asked Structured Streaming interview topic.

## What you'll learn
- Event time vs processing time
- How the watermark is computed and when it moves
- What happens to an event that's late but within the watermark, and one that's too late
- Watermarks for deduplication (`dropDuplicatesWithinWatermark`)
- Choosing the delay

**Lab:** [project/labs/lab_06_watermarks_late_data.py](project/labs/lab_06_watermarks_late_data.py) · output in [results/labs/lab_06_watermarks_late_data.txt](project/results/labs/lab_06_watermarks_late_data.txt)

---

## 1. Event time vs processing time
- **Event time**: when it happened (the `event_time` field in the order). Use this for business metrics.
- **Processing time**: when Spark saw it. Grouping by it gives different numbers on every replay.

## 2. The rule
```
watermark = max(event_time seen so far) - delay        (updated at the END of each batch, never goes back)
- a window whose end <= watermark is FINAL: append mode emits it, its state is deleted
- an event that belongs only to final windows is LATE and dropped (for dedup and joins: event_time < watermark)
```
```python
(orders.withWatermark("event_time", "5 minutes")
       .groupBy(F.window("event_time", "10 minutes"))
       .agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue"))
       .writeStream.outputMode("append") ...)
```

## 3. Lab: three rounds of events, 10-minute windows, 5-minute delay
```
Round 1: events at 10:01, 10:04, 10:12
    watermark after run: 10:07 | final windows written so far: []
Round 2: events at 10:16, 10:08 (late but within the watermark), 10:22
    watermark after run: 10:17 | final windows: [('10:00','10:10', 3, 250.0)]
Round 3: an event at 10:03 (too late: watermark is 10:17) and one at 10:31
    watermark after run: 10:26 | late rows dropped this run: 1
    final windows: [('10:00','10:10', 3, 250.0), ('10:10','10:20', 2, 200.0)]
```
Walk through it:
1. After round 1 the max is 10:12 → watermark 10:07. Window 10:00–10:10 might still get events: nothing written.
2. 10:08 arrives in round 2. It's after the watermark (10:07), so it's accepted into 10:00–10:10 (3 orders). Max 10:22 → watermark 10:17 ≥ 10:10, so that window is final and written.
3. 10:03 arrives in round 3. Its window closed long ago: dropped and counted in `numRowsDroppedByWatermark` (query progress). Watermark 10:26 closes 10:10–10:20.

Spark guarantees events *within* the delay are counted; events later than that are **probably** dropped (not guaranteed: if the watermark hasn't moved yet, or their window is still open, they still count). Exercise 13 shows an event older than the watermark being counted because its window hadn't closed yet.

## 4. Watermark for dedup
```python
events.withWatermark("event_time", "10 minutes").dropDuplicatesWithinWatermark(["order_id"])
```
Keeps each `order_id` in state only until the watermark passes, instead of forever with plain `dropDuplicates`. The mini project uses it for producer retries: 122 duplicates removed. (Spark 3.5+; tested in [project/tests/](project/tests/test_streaming_cdc.py).)

## 5. Choosing the delay
| Delay too small | Delay too large |
|---|---|
| Late events dropped, numbers too low | Results appear later (append mode), more state memory |

Measure how late events really are (p99 of `processing_time - event_time`) and set the delay above it. Keep the dropped events visible: count them from query progress, or land everything raw in bronze so a batch job can correct the gold table later (Lambda-style correction, Ch 25).

With **multiple streams** (joins, unions) the global watermark is the **minimum** of the inputs by default (`spark.sql.streaming.multipleWatermarkPolicy=min`), so one slow stream holds everything back (lesson 08).

## 6. Interview answer
> "The watermark is max event time minus an allowed delay. Late events after the watermark are still counted; older ones are dropped. It tells Spark when a window is final so append mode can emit it and state can be cleaned up. I pick the delay from measured lateness and keep raw data in bronze to fix the rare very-late event in batch."

---

**Next:** [07: Windowed Aggregations: Tumbling, Sliding, Session](07-windowed-aggregations.md)

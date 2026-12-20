# 03: Event Time, Watermarks and Windows

> Events arrive late and out of order: phones lose signal, Kafka partitions move at different speeds. Flink lets you compute on **event time** (when it happened) and uses **watermarks** to decide when a window has seen "enough". The watermark delay is a business decision: lower latency or more complete results.

**Code:** [project/labs/lab_03_event_time_windows.py](project/labs/lab_03_event_time_windows.py) · **Output:** [results/lab_03_event_time_windows.txt](project/results/lab_03_event_time_windows.txt)

---

## 1. The lab
```
1) TUMBLE 5 min, watermark = max event time - 5 s: 48 window rows, 357 of 361 placed events counted
   dropped as late: 4 (arrived after their window closed); matches the Python simulation: True
     e000000 Bengaluru event time 13:30:20 arrived 308 s late
     e000819 Bengaluru event time 14:18:55 arrived 352 s late
     e000852 Hyderabad event time 14:19:54 arrived 410 s late
2) watermark - 10 min: 361 of 361 counted, dropped 0; matches Python: True
   cost: each window is emitted only when the watermark passes its end, i.e. 10 minutes after it closes
3) HOP 15 min every 5 min: 14 windows (each event counted in 3); CUMULATE 15-min steps within 1 hour: 6 windows
   13:00-13:45 94; 13:00-14:00 182; 14:00-14:15 88; 14:00-14:30 179
4) DataStream: watermark 5 s + allowed lateness 5 min + side output
   51 window results, of which 3 are updated re-fires caused by late events within the 5 min
   1 events later than that went to the side output instead of being lost; matches Python: True
     side output: e000852 Hyderabad event time 14:19:54 (window ended 14:20, plus 5 min lateness)
```
The Python simulation reproduces Flink exactly: watermark = highest event time seen so far − delay; an event whose window already ended before the watermark is dropped. Knowing this rule lets you predict data loss before it happens.

## 2. Watermarks
A watermark with timestamp *W* says "no more events with time ≤ *W* are expected". Windows ending at or before *W* fire; event-time timers ≤ *W* fire.
```sql
CREATE TABLE events (
  ..., ts TIMESTAMP(3),
  WATERMARK FOR ts AS ts - INTERVAL '5' SECOND      -- bounded out-of-orderness: 5 seconds
) WITH (...);
```
```python
WatermarkStrategy.for_bounded_out_of_orderness(Duration.of_seconds(5)).with_timestamp_assigner(...)
```
| Watermark delay | Latency | Late data dropped |
|---|---|---|
| 5 s | Results ~5 s after each window | 4 events here |
| 10 min | Results 10 min after each window | 0 here |

Rules of thumb:
- Measure the real lateness distribution (p99, p99.9 of `arrival − event time`) and pick the delay from it.
- A source's watermark is the **minimum across its partitions**. One **idle** partition holds everything back: set `table.exec.source.idle-timeout` (SQL) or `.with_idleness()` (DataStream).
- **Watermark alignment** stops a fast partition from running far ahead of a slow one and bloating state.

## 3. Window types
| Window | SQL | Use |
|---|---|---|
| **Tumbling** | `TUMBLE(TABLE t, DESCRIPTOR(ts), INTERVAL '5' MINUTES)` | Fixed, non-overlapping buckets: revenue per 5 min |
| **Hopping (sliding)** | `HOP(TABLE t, DESCRIPTOR(ts), INTERVAL '5' MINUTES, INTERVAL '15' MINUTES)` | Moving averages: last 15 min, updated every 5 (each event in 3 windows) |
| **Cumulating** | `CUMULATE(TABLE t, DESCRIPTOR(ts), INTERVAL '15' MINUTES, INTERVAL '1' HOURS)` | Running totals within a day/hour: 13:00–13:45, 13:00–14:00 |
| **Session** | `SESSION(TABLE t PARTITION BY k, DESCRIPTOR(ts), INTERVAL '25' MINUTES)` | Activity bursts separated by a gap (exercise 2) |
| Global + custom trigger | DataStream only | Count-based or special rules |

Window table-valued functions (TVFs) are the modern SQL syntax; group by `window_start, window_end`.

## 4. Late data: three options
1. **Drop** (SQL default): simple, loses data silently. Monitor `numLateRecordsDropped`.
2. **Allowed lateness** (DataStream): keep window state for N more minutes and **re-fire** an updated result for each late event (3 re-fires here). Downstream must handle updates (upsert by window key).
3. **Side output** for anything later: route to a topic or table and reconcile in batch (1 event here). Never lose data you could correct later.

A lakehouse pattern combines them: streaming results for the dashboard, plus a nightly batch job that recomputes yesterday from the full data.

## 5. Processing time
Processing-time windows (`PROCTIME()`) use the machine clock: lowest latency, but results change if you replay, and a backlog after an outage lands in the wrong windows. Use them only for operational metrics where "when we processed it" is the point.

## Check yourself
1. Why did e000000, which happened at 13:30:20, get dropped with a 5-second watermark?
2. One Kafka partition stops receiving data. What happens to every window, and how do you fix it?
3. Finance needs exact hourly revenue; ops needs a dashboard within 10 seconds. Design the watermark and late-data handling for both.

---

**Next:** [04: Keyed State and Timers](04-state-and-timers.md)

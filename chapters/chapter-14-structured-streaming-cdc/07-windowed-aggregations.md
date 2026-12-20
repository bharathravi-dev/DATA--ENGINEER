# 07: Windowed Aggregations: Tumbling, Sliding, Session

> "Revenue per 15 minutes", "orders in the last hour, updated every 5 minutes", "a customer's browsing session". Three window types cover almost every streaming metric.

## What you'll learn
- `window()` for tumbling and sliding windows, `session_window()` for sessions
- How many windows one event lands in
- Why session windows need append mode (in Spark 4.0)

**Lab:** [project/labs/lab_07_windowed_aggregations.py](project/labs/lab_07_windowed_aggregations.py) · output in [results/labs/lab_07_windowed_aggregations.txt](project/results/labs/lab_07_windowed_aggregations.txt)

---

## 1. Same events, three windows
```
tumbling_10min                 sliding_10min_every_5            session_gap_10min
c1 [10:00-10:10) 3             c1 [09:55-10:05) 2               c1 [10:00-10:17) 3
c1 [10:30-10:40) 2             c1 [10:00-10:10) 3               c1 [10:30-10:43) 2
c2 [10:00-10:10) 2             c1 [10:05-10:15) 1  ...          c2 [10:05-10:28) 4
c2 [10:10-10:20) 2             c2 [10:15-10:25) 1
```
| Window | Code | Each event is in | Use |
|---|---|---|---|
| Tumbling | `F.window("event_time", "10 minutes")` | exactly 1 window | Per-period KPIs (gold tables) |
| Sliding | `F.window("event_time", "10 minutes", "5 minutes")` | length / slide = 2 windows | Moving averages, "last hour, every 5 min" |
| Session | `F.session_window("event_time", "10 minutes")` | 1 session, length depends on data | User sessions, rider shifts |

The gap can be dynamic: `F.session_window("event_time", F.when(F.col("type") == "app", "5 minutes").otherwise("20 minutes"))`.

## 2. Session windows and output modes
Sessions merge when a new event falls within the gap of an existing one, so a session isn't final until the watermark passes `last event + gap`. In the lab (Spark 4.0.5) update mode was rejected for session windows; append works, and a "clock" event at 11:30 moved the watermark so the sessions were emitted. In production, time moves by itself. ⚠️ VERIFY on newer Spark versions.

## 3. Window columns
`window` is a struct: select `window.start`, `window.end`. Windows align to the epoch (00:00 UTC) unless you pass a `startTime` offset, so set `spark.sql.session.timeZone` explicitly (the labs use UTC) and convert for display.

## 4. Interview answer
> "Tumbling windows are fixed buckets, sliding windows overlap so one event counts in several, and session windows close after a gap of inactivity. All are stateful, so I add a watermark so finished windows are emitted in append mode and their state is cleaned up."

---

**Next:** [08: Stream-static and Stream-stream Joins](08-stream-joins.md)

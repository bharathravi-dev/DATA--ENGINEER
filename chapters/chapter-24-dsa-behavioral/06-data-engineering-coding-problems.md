# 06: Data Engineering Coding Problems

> Many DE coding rounds skip puzzles and ask you to process data in plain Python: dedupe, sessionize, top-N per group, join, parse logs, build SCD2 history. They're the SQL patterns you know, written as loops and dicts, with attention to memory and edge cases.

**Code:** [project/dsa/data_engineering.py](project/dsa/data_engineering.py) and `dedupe_keep_latest` in [arrays_hashing.py](project/dsa/arrays_hashing.py)

---

## 1. The problems and their SQL twins
| Function | SQL equivalent | Python idea |
|---|---|---|
| `dedupe_keep_latest` | `ROW_NUMBER() OVER (PARTITION BY k ORDER BY ts DESC) = 1` | dict of best row per key |
| `sessionize` | `LAG` + gap flag + running `SUM` → session id | sort per user, start a new session after a gap |
| `top_n_per_group` | `ROW_NUMBER() ... <= n` | a size-n min-heap per group |
| `running_total` | `SUM() OVER (ORDER BY ...)` | accumulate |
| `hash_join` | `INNER JOIN` | build a dict on the smaller side, probe with the bigger |
| `parse_log_line` | — | careful string parsing with quoted values |
| `scd2_apply` | SCD2 MERGE (Ch 4) | close the open version, open a new one, skip no-op changes |

## 2. What interviewers probe
- **Edge cases:** empty input, ties, null keys, unsorted input, duplicate events, time zones.
- **Memory:** "the file is 50 GB": stream it line by line, use generators, keep only per-key state; partition by hash of key into files if the state doesn't fit; or say "this is a Spark job" and sketch it.
- **Determinism:** ties broken explicitly (the heap stores `-index` to keep the earlier row).
- **Testing:** small hand-made cases with known answers, like the tests here.

## 3. Walk-through: sessionize
```python
times.sort()
sessions, start, prev, n = [], times[0], times[0], 1
for t in times[1:]:
    if t - prev > timedelta(minutes=gap):
        sessions.append((start, prev, n)); start, n = t, 0
    prev, n = t, n + 1
sessions.append((start, prev, n))
```
Then say the scale version: in Spark, `LAG(ts) OVER (PARTITION BY user ORDER BY ts)`, flag gaps, cumulative sum of flags as the session id; in streaming, session windows with a watermark (Ch 14).

## 4. Practice prompts (no LeetCode equivalents; write and test them yourself)
1. Given order events (`order_id, status, ts`), return each order's final status and time to delivery.
2. Read a CSV of payments and print revenue per city per day, streaming (no pandas), handling bad rows.
3. Merge two sorted files of `(customer_id, value)` that don't fit in memory (describe), then code it for small lists.
4. Find users active on 3 consecutive days.
5. Flatten nested JSON into dotted column names (Ch 10).
6. Detect gaps in a sequence of hourly partition names.

---

**Next:** [07: The 75–100 Problem Plan](07-practice-plan-100-problems.md)

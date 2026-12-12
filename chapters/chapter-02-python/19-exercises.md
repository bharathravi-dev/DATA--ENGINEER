# 19: Practice Exercises

> **30 exercises**, the kind asked in data engineering Python rounds: data manipulation, parsing, files, and small algorithms that show up in pipelines. Solutions: [20-solutions.md](20-solutions.md#exercise-solutions).
> Rules: standard library only (no pandas) unless stated. Write a function with type hints, and test it on the given example. **Try for at least 15 minutes before looking.**

**Interview approach:** restate the problem, ask about edge cases (empty input? duplicates? case?), write a simple version first, then improve it. Say the time complexity out loud.

---

## Easy (E1–E10): 5–10 minutes each

| # | Problem | Example |
|---|---|---|
| E1 | Reverse each word in a sentence, keeping the word order. | `"data is fun"` → `"atad si nuf"` |
| E2 | Count each character in a string (ignoring spaces), ordered by count descending, then alphabetically. | `"data eng"` → `[('a', 2), ('d', 1), ('e', 1), ('g', 1), ('n', 1), ('t', 1)]` |
| E3 | Given order dicts with messy `status` values, return the counts per normalized status. | `[{"status": " delivered"}, {"status": "DELIVERED"}, {"status": "Shipped"}]` → `{'DELIVERED': 2, 'SHIPPED': 1}` |
| E4 | Remove duplicates from a list, preserving the order. | `[3, 1, 3, 2, 1]` → `[3, 1, 2]` |
| E5 | Merge two dicts, **summing** the values of common keys. | `{"a": 1, "b": 2}`, `{"b": 3, "c": 4}` → `{'a': 1, 'b': 5, 'c': 4}` |
| E6 | Find the missing numbers in a list that should contain 1..n. | `[1, 2, 4, 7]`, n=7 → `[3, 5, 6]` |
| E7 | Check that every row (dict) has the same keys as the first row; return the indexes of the rows that differ. | → `[2]` |
| E8 | Convert a list of `(name, dept)` tuples to `{dept: sorted names}`. | `[("Ravi", 1), ("Asha", 1), ("Priya", 2)]` → `{1: ['Asha', 'Ravi'], 2: ['Priya']}` |
| E9 | Return the top 3 orders by amount as `(order_id, amount)`, without sorting the whole list. | Use `heapq` |
| E10 | Convert seconds into `"HH:MM:SS"`. | `3725` → `"01:02:05"` |

## Medium (M1–M12): 10–20 minutes each

| # | Problem |
|---|---|
| M1 | Parse `practice-data/app.log`: return `{level: count}` and the list of WARNING messages. |
| M2 | Flatten an arbitrarily nested dict, **including lists** (list items get index keys): `{"a": {"b": 1}, "tags": ["x", "y"]}` → `{"a_b": 1, "tags_0": "x", "tags_1": "y"}`. |
| M3 | Sessionize `events.jsonl`: per user, start a new session after a gap of more than 30 minutes. Return `{user_id: number_of_sessions}` (skip the bad line). |
| M4 | Return the first non-repeating character in a string, or None. `"swiss"` → `"w"`. |
| M5 | Two-sum: return the indexes of two numbers in a list that add up to the target (O(n)). `[60800, 800, 12000, 7000]`, target 19000 → `(2, 3)`. |
| M6 | Merge overlapping intervals: `[(1, 3), (2, 6), (8, 10), (9, 12)]` → `[(1, 6), (8, 12)]`. |
| M7 | Write records to JSONL part files of at most N records each (`part-0000.jsonl`, `part-0001.jsonl`…); return the list of paths. |
| M8 | Compare two schemas (`{column: type}`); return the added columns, removed columns and changed types. |
| M9 | Given `(date, value)` pairs with missing dates, produce a complete daily series (missing → 0) and a 3-day rolling average. |
| M10 | Left-join orders to customers (both lists of dicts) on `customer_id`; missing customers get `name = "UNKNOWN"`. O(n + m). |
| M11 | Run-length encode `"aaabccdddd"` → `"a3b1c2d4"`, and write the decoder. |
| M12 | Check whether brackets are balanced: `"{[()]}"` → True, `"([)]"` → False. |

## Hard (H1–H8): 20–40 minutes each

| # | Problem |
|---|---|
| H1 | A `@retry(exceptions, attempts, base_delay)` decorator with exponential backoff that **only** retries the given exceptions, takes an injectable `sleep` function (for testing), and re-raises after the last attempt. |
| H2 | A **token-bucket rate limiter** class: `RateLimiter(rate_per_sec, capacity, clock)` with `allow() -> bool`. Use an injectable clock so it's testable. |
| H3 | The top-K most frequent words in a (potentially huge) text file, streaming line by line. Discuss memory. |
| H4 | **SCD Type 2 in pure Python:** given current dimension rows (`id, city, valid_from, valid_to, is_current`) and incoming changes (`id, city, change_date`), return the new dimension (close the changed rows, insert new versions, add new ids). |
| H5 | **Schema drift detector:** for every CSV in a folder, compare its header to a reference header and report the extra and missing columns per file. |
| H6 | **DAG task ordering:** given `{task: [dependencies]}`, return a valid execution order (a topological sort); raise an error on a cycle. |
| H7 | **Streaming dedupe with a window:** from a generator of events, drop any event whose `event_id` was seen in the last N events (memory-bounded). |
| H8 | **Partition a CSV by a column:** stream a CSV and write one output file per value of a column (e.g. `status=DELIVERED.csv`), keeping the header in each. Return the row counts per file. |

---

## Bonus: predict the output (common in interviews)
```python
# 1
a = [1, 2, 3]; b = a; b += [4]; print(a)
# 2
def f(x, l=[]): l.append(x); return l
print(f(1), f(2))
# 3
print([i * j for i in range(1, 3) for j in range(1, 3)])
# 4
print({True: "a", 1: "b", 1.0: "c"})
# 5
x = (1, [2, 3]); x[1].append(4); print(x)
# 6
print(sorted(["b", "A", "c", "B"]), sorted(["b", "A", "c", "B"], key=str.lower))
# 7
print(0.1 + 0.2 == 0.3, round(2.5), round(3.5))
# 8
gen = (x * x for x in range(3)); print(sum(gen), sum(gen))
```
Answers are at the end of [20-solutions.md](20-solutions.md#predict-the-output-answers).

**Next:** [20-solutions.md](20-solutions.md)

# 13: Solutions

✅ solutions run in [project/solutions/solutions.py](project/solutions/solutions.py), each compared with a brute-force version on random inputs; output in [results/solutions.txt](project/results/solutions.txt).

## 1. ✅ Move zeroes
A write pointer for the next non-zero slot; swap each non-zero into it. O(n), O(1) space.

## 2. Brute-force top-k
`sorted(Counter(items).items(), key=lambda kv: (-kv[1], first_index[kv[0]]))[:k]`; compare on random lists of letters.

## 3. ✅ Buy and sell once
Track the lowest price so far and the best `price - lowest`. O(n).

## 4. Squares of a sorted array
Pointers at both ends; the larger absolute value's square goes at the back of the output; move that pointer. O(n).

## 5. ✅ Character replacement
Sliding window with letter counts; the window is valid while `length - most_common_count <= k`. The max count never needs to decrease for the answer to stay correct, so the window just slides. O(n).

## 6. Koko
Binary search speed in `[1, max(piles)]`; `hours(speed) = sum(ceil(p / speed))`; find the smallest speed with hours ≤ h. O(n log max).

## 7. ✅ Meeting rooms II
Sort by start; a min-heap of end times; reuse the earliest-ending room if it's free. Rooms = heap size. O(n log n).

## 8. Decode string
Stack of (string so far, repeat count); on `]` pop and repeat. Numbers can have several digits.

## 9. ✅ Consecutive days
Python: per user, a set of days; a streak starts at a day whose previous day is absent; check the next two days. SQL:
```sql
WITH d AS (SELECT DISTINCT user_id, order_date FROM orders),
g AS (SELECT user_id, order_date, order_date - CAST(ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_date) AS INT) AS grp FROM d)
SELECT DISTINCT user_id FROM g GROUP BY user_id, grp HAVING count(*) >= 3;
```

## 10. Islands
For each unvisited land cell, BFS with a deque marking neighbours; count BFS starts. O(rows × cols).

## 11. ✅ External sort
Sort fixed-size chunks (runs), then `heapq.merge(*runs)` streams the merged output. On disk: write each run to a file and merge with one buffered reader per file.

## 12–13
Follow the test style in [tests/test_dsa.py](project/tests/test_dsa.py). For 13, expect the two-pointer version to be a few times faster; both are O(n log n) vs O(n), and Python's C sort is fast, so measure rather than assume.

## 14–20
Use the rubrics in lessons 08 and 11. For 20, a good "why data engineering" answer names a concrete thing you enjoyed building (a pipeline you made reliable, a number you made trustworthy) and links it to the role; "why this company" names their product, data challenges and something specific from their engineering blog or job description.

---

**Next:** [14: Interview Questions](14-interview-questions.md)

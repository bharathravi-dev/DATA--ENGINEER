# 01: DSA Rounds for Data Engineers, and the Python Toolkit

> Product companies (and many service companies' senior roles) include one coding round. For data engineers it's usually easy-to-medium: hashmaps, two pointers, sliding windows, sorting, stacks, plus "SQL in Python" problems like dedup and sessionization. You don't need competitive programming; you need the 6–7 patterns and clean Python.

## What you'll learn
- What the round looks like and how it's scored
- Big-O in practice (with a timing lab)
- The Python standard library pieces that solve half the problems
- A step-by-step routine for any problem

**Lab:** [project/labs/lab_01_complexity.py](project/labs/lab_01_complexity.py) · output [results/lab_01_complexity.txt](project/results/lab_01_complexity.txt)

---

## 1. The round
- 45–60 minutes, 1–2 problems, shared editor (often no autocomplete, sometimes no running).
- Scored on: understanding the problem, a working solution, complexity analysis, code clarity, testing your own code, communication.
- Data-engineering flavour: SQL problems (Ch 1) are a separate round at most companies; the Python round leans on arrays/strings/hashmaps and data-processing tasks (lesson 06).

## 2. Big-O you must be fluent in
| Complexity | Example | 1M items |
|---|---|---|
| O(1) | dict/set lookup | instant |
| O(log n) | binary search | ~20 steps |
| O(n) | one pass with a hashmap | fast |
| O(n log n) | sorting | fast |
| O(n²) | nested loops over the input | ~10¹² steps: never finishes |
The lab times three problems both ways:
```
       n |  has_duplicate O(n^2)   set O(n) |  two_sum O(n^2)  hashmap O(n)
     500 |                0.006s    0.0000s |          0.005s       0.0001s
   2,000 |                0.092s    0.0002s |          0.061s       0.0002s
   8,000 |                1.194s    0.0011s |          1.238s       0.0012s
```
4× more data → 16× slower for O(n²), 4× for O(n). Same reason a Spark cross join dies and a hash join doesn't.

## 3. The Python toolkit
| Tool | Use |
|---|---|
| `dict`, `set` | O(1) lookups: seen-before, counts, index maps |
| `collections.Counter` | frequency counts, `most_common(k)` |
| `collections.defaultdict(list)` | grouping |
| `collections.deque` | queues, sliding windows, BFS (O(1) both ends) |
| `heapq` | top-k, k-way merge, scheduling (min-heap; negate for max) |
| `bisect` | binary search on sorted lists (`bisect_left/right`) |
| `sorted(key=...)`, `itertools` | sorting by keys; combinations for brute force |
| slicing, `enumerate`, `zip` | clean loops |

## 4. The routine (say it out loud)
1. **Restate** the problem and ask about edge cases: empty input, duplicates, negatives, size limits.
2. **Examples:** walk one small example by hand.
3. **Brute force first** (one sentence + its complexity), then improve: "can a hashmap remove the inner loop? is the input sorted? is it a window?"
4. **Code** the better version with clear names.
5. **Test** by tracing your example and an edge case; fix bugs calmly.
6. **Complexity:** time and space, and what you'd do for data that doesn't fit in memory (that's where data engineers shine: sort/merge, hashing into partitions, streaming).

## 5. How this chapter's code is checked
Every solution in [project/dsa/](project/dsa/) is tested against a **brute-force version on 300 random inputs** ([tests/test_dsa.py](project/tests/test_dsa.py)). That's also the best way to practise: write the slow obvious version, then the fast one, and compare them.

## Check yourself
1. Why is a dict lookup O(1) on average, and when isn't it?
2. Which structure gives O(1) appends and pops at both ends?
3. Recite the six-step routine.

---

**Next:** [02: Arrays, Strings, Hashmaps and Sets](02-arrays-strings-hashmaps.md)

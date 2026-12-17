# Chapter 24 project: DSA practice code and behavioral tools

| File | What |
|---|---|
| [dsa/arrays_hashing.py](dsa/arrays_hashing.py) | 11 problems: two sum, duplicates, anagrams, top-k, product except self, consecutive runs, palindromes, subarray sums, dedupe latest |
| [dsa/two_pointers_window.py](dsa/two_pointers_window.py) | 10 problems: pair sums, 3sum, water container, merges, fixed/variable/monotonic windows, events in last n seconds |
| [dsa/sorting_search.py](dsa/sorting_search.py) | 8 problems: merge sort, binary search variants, rotated search, ship capacity, intervals, kth largest, as-of lookup |
| [dsa/stacks_queues.py](dsa/stacks_queues.py) | 8 problems: brackets, next warmer day, RPN, min stack, queue from stacks, paths, k-way merge, topological sort |
| [dsa/data_engineering.py](dsa/data_engineering.py) | 6 DE-style problems: sessionize, top-N per group, running total, hash join, log parsing, SCD2 apply |
| [tests/test_dsa.py](tests/test_dsa.py) | 10 tests: every solution vs brute force on random inputs, plus edge cases |
| [labs/lab_01_complexity.py](labs/lab_01_complexity.py) | O(n²) vs O(n) timings |
| [solutions/solutions.py](solutions/solutions.py) | exercises 1, 3, 5, 7, 9, 11, checked against brute force |
| [star_check.py](star_check.py) | checks a STAR story: sections, numbers, I vs we, length |
| [behavioral/](behavioral/) | STAR template, an example story, the project pitch template |

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./run_local.sh
python star_check.py behavioral/my_story.md
```

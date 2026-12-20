# 03: Two Pointers and Sliding Window

> Two pointers work on sorted data or from both ends; sliding windows work on contiguous ranges. Both turn O(n²) into O(n) by never moving a pointer backwards. Data engineers know the window idea already: it's a windowed aggregate.

**Code:** [project/dsa/two_pointers_window.py](project/dsa/two_pointers_window.py)

---

## 1. Two pointers
Use when the input is **sorted** (or you can sort it) or you're comparing **both ends**.
| Function | Idea |
|---|---|
| `pair_sum_sorted` | left/right pointers; move left if the sum is too small, right if too big |
| `three_sum` | sort, fix one value, two-pointer the rest; skip duplicates |
| `max_water` | start wide; move the shorter wall (the only way to possibly improve) |
| `merge_sorted` | one pointer per list (the merge in merge sort and in a sort-merge join) |
| `remove_duplicates_sorted` | read pointer and write pointer, in place |

## 2. Sliding window
Use for **contiguous** subarrays/substrings with a condition.
- **Fixed size k:** add the new element, remove the one leaving (`max_sum_window`).
- **Variable size:** grow the right edge; shrink the left while the window is invalid (`longest_unique_substring`, `min_window_containing`).
- **Monotonic deque:** window max/min in O(n) (`sliding_window_max`).
- **Time-based window:** count events in the last n seconds (`events_in_last_n_seconds`) = a rate limiter = `COUNT(*) OVER (ORDER BY ts RANGE BETWEEN n PRECEDING AND CURRENT ROW)`.

## 3. Walk-through: longest substring without repeats
```python
last, start, best = {}, 0, 0
for i, ch in enumerate(s):
    if ch in last and last[ch] >= start:   # repeat inside the window
        start = last[ch] + 1                # jump the left edge past it
    last[ch] = i
    best = max(best, i - start + 1)
```
Each index enters and leaves the window once: O(n). The `last[ch] >= start` check matters: an old occurrence before the window doesn't count (try `"abba"`).

## 4. Template for variable windows
```python
left = 0
for right, x in enumerate(items):
    add(x)
    while not valid():
        remove(items[left]); left += 1
    record(right - left + 1)
```

## Practice (LeetCode names)
Two Sum II (167), 3Sum (15), Container With Most Water (11), Merge Sorted Array (88), Remove Duplicates from Sorted Array (26), Move Zeroes (283), Best Time to Buy and Sell Stock (121), Longest Substring Without Repeating Characters (3), Longest Repeating Character Replacement (424), Permutation in String (567), Minimum Window Substring (76), Sliding Window Maximum (239), Maximum Average Subarray I (643), Trapping Rain Water (42).

---

**Next:** [04: Sorting and Binary Search](04-sorting-binary-search.md)

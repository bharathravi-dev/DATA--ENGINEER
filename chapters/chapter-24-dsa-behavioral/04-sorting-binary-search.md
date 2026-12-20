# 04: Sorting and Binary Search

> Sorting makes many problems easy (intervals, duplicates, two pointers). Binary search finds things in O(log n), and "binary search on the answer" solves a surprising family of medium problems. Both also explain how databases and Spark work underneath.

**Code:** [project/dsa/sorting_search.py](project/dsa/sorting_search.py)

---

## 1. Sorting
- Python's `sorted()`/`list.sort()` is Timsort: O(n log n), stable. Use `key=` (e.g. `key=lambda r: (r.city, -r.amount)`).
- Know merge sort (`merge_sort`): divide, sort halves, merge. It's the basis of **external sorting** (sort chunks that fit in memory, merge them from disk) and of Spark's sort-merge join.
- Sort first, then scan: `merge_intervals` (sort by start, extend or start new), meeting rooms, finding duplicates in O(1) extra space.

## 2. Binary search
Three versions to know cold:
| Function | Returns |
|---|---|
| `binary_search` | index of target or -1 |
| `first_at_or_after` | lower bound: first index with value ≥ t (what `bisect_left` does) |
| `as_of_lookup` | value in effect at time t: `bisect_right(times, t) - 1` (an SCD2 point-in-time lookup) |
Write `lo, hi` and the loop condition carefully: `while lo <= hi` for exact search, `while lo < hi` with `hi = mid` for lower bound. Test with 0, 1 and 2 elements.

## 3. Variants
- **Rotated sorted array** (`search_rotated`): one half is always sorted; decide which side the target is on.
- **Binary search on the answer** (`min_capacity_to_ship`): the answer is a number in a range, and "is capacity C enough?" is monotonic. Search the smallest C that works: O(n log range). Same idea: minimum eating speed, split array largest sum, smallest cluster size that meets an SLA.
- **Heaps for top-k** (`kth_largest`): keep a min-heap of size k: O(n log k), works on streams.

## 4. Data-engineering link
Partition pruning, Parquet min/max statistics, and Delta's data skipping are binary-search-like ideas: skip what can't match. Z-ordering/clustering makes those ranges tight.

## Practice (LeetCode names)
Binary Search (704), Search Insert Position (35), First Bad Version (278), Find Minimum in Rotated Sorted Array (153), Search in Rotated Sorted Array (33), Koko Eating Bananas (875), Capacity To Ship Packages (1011), Time Based Key-Value Store (981), Merge Intervals (56), Insert Interval (57), Meeting Rooms II (253), Kth Largest Element in an Array (215), Sort Colors (75), Median of Two Sorted Arrays (4, stretch).

---

**Next:** [05: Stacks, Queues and Heaps](05-stacks-queues-heaps.md)

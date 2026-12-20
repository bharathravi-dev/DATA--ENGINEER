# 02: Arrays, Strings, Hashmaps and Sets

> Most easy and many medium problems become one pass with a hashmap: remember what you've seen, look up what you need. Learn to spot "I need to find a matching earlier item" and reach for a dict.

**Code:** [project/dsa/arrays_hashing.py](project/dsa/arrays_hashing.py) · tests in [tests/test_dsa.py](project/tests/test_dsa.py)

---

## 1. The core idea: trade space for time
Nested loops ask "for each item, scan everything else" (O(n²)). A hashmap answers "have I seen the complement / this key before?" in O(1), so one pass is enough (O(n) time, O(n) space).

## 2. Problems in the module
| Function | Pattern | Complexity |
|---|---|---|
| `two_sum` | store value → index; look up `target - x` | O(n) |
| `has_duplicate` | set of seen values | O(n) |
| `is_anagram`, `group_anagrams` | Counter equality; sorted word as group key | O(n), O(n·k log k) |
| `top_k_frequent` | Counter + bucket by frequency | O(n) |
| `product_except_self` | prefix and suffix products (no division) | O(n) |
| `longest_consecutive` | set; start counting only at run starts | O(n) |
| `first_unique_char` | Counter then scan | O(n) |
| `is_palindrome` | two pointers skipping non-alphanumerics | O(n) |
| `subarray_sum_equals_k` | prefix sums + counts of earlier prefix sums | O(n) |
| `dedupe_keep_latest` | dict of best record per key (SQL `ROW_NUMBER() = 1`) | O(n) |

## 3. Walk-through: subarray sum equals k
Brute force tries every (i, j): O(n²). Insight: `sum(i..j) = prefix[j] - prefix[i-1]`. So for each prefix, count how many earlier prefixes equal `prefix - k`:
```python
count, pre, seen = 0, 0, Counter({0: 1})
for x in nums:
    pre += x
    count += seen[pre - k]   # earlier prefixes that make a k-sum ending here
    seen[pre] += 1
```
The `{0: 1}` handles subarrays that start at index 0. This prefix-sum + hashmap trick also solves "longest subarray with sum k", "subarrays divisible by k", and running-balance problems.

## 4. Strings in Python
- Strings are immutable: build with a list and `"".join(parts)`, not `+=` in a loop.
- `Counter(s)` for letter counts; `ord(c) - ord('a')` for a 26-slot array when you want O(1) space.
- `s.isalnum()`, `s.lower()`, `s.split()`, `s[::-1]` are your friends; say when you use them.

## 5. Data-engineering link
`dedupe_keep_latest` is `ROW_NUMBER() OVER (PARTITION BY key ORDER BY ts DESC) = 1` in one pass. `group_anagrams` is a `GROUP BY` on a computed key. Interviewers like it when you make that connection.

## Practice (LeetCode names)
Two Sum (1), Contains Duplicate (217), Valid Anagram (242), Group Anagrams (49), Top K Frequent Elements (347), Product of Array Except Self (238), Longest Consecutive Sequence (128), First Unique Character (387), Valid Palindrome (125), Subarray Sum Equals K (560), Ransom Note (383), Isomorphic Strings (205), Majority Element (169), Valid Sudoku (36), Encode and Decode Strings (271).

---

**Next:** [03: Two Pointers and Sliding Window](03-two-pointers-sliding-window.md)

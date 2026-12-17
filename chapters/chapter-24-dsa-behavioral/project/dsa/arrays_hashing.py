"""Arrays, strings, hashmaps and sets. Each function is a classic interview problem in FoodRun clothes.
Complexities are in the docstrings; tests compare every solution with a brute-force version."""
from collections import Counter, defaultdict


def two_sum(amounts, target):
    """Indices (i, j), i < j, of two orders whose amounts add up to target, or None. O(n) time, O(n) space."""
    seen = {}
    for j, a in enumerate(amounts):
        if target - a in seen:
            return seen[target - a], j
        seen[a] = j
    return None


def has_duplicate(order_ids):
    """True if any order id repeats. O(n) with a set."""
    seen = set()
    for x in order_ids:
        if x in seen:
            return True
        seen.add(x)
    return False


def is_anagram(a, b):
    """Same letters, same counts (ignoring case and spaces). O(n)."""
    norm = lambda s: Counter(s.replace(" ", "").lower())  # noqa: E731
    return norm(a) == norm(b)


def group_anagrams(words):
    """Group words that are anagrams of each other; groups and words in first-seen order. O(n k log k)."""
    groups = defaultdict(list)
    for w in words:
        groups["".join(sorted(w))].append(w)
    return list(groups.values())


def top_k_frequent(items, k):
    """The k most frequent items (ties broken by first appearance). O(n) counting + bucket sort."""
    counts = Counter(items)
    first = {}
    for i, x in enumerate(items):
        first.setdefault(x, i)
    buckets = defaultdict(list)
    for x, c in counts.items():
        buckets[c].append(x)
    out = []
    for c in range(len(items), 0, -1):
        for x in sorted(buckets.get(c, []), key=first.get):
            out.append(x)
            if len(out) == k:
                return out
    return out


def product_except_self(nums):
    """out[i] = product of all nums except nums[i], without division. O(n) with prefix and suffix products."""
    n = len(nums)
    out = [1] * n
    pre = 1
    for i in range(n):
        out[i], pre = pre, pre * nums[i]
    suf = 1
    for i in range(n - 1, -1, -1):
        out[i] *= suf
        suf *= nums[i]
    return out


def longest_consecutive(days):
    """Length of the longest run of consecutive integers (e.g. a customer's order-day streak). O(n) with a set."""
    s, best = set(days), 0
    for x in s:
        if x - 1 not in s:                 # only start counting at the beginning of a run
            y = x
            while y + 1 in s:
                y += 1
            best = max(best, y - x + 1)
    return best


def first_unique_char(s):
    """Index of the first non-repeating character, or -1. O(n)."""
    c = Counter(s)
    return next((i for i, ch in enumerate(s) if c[ch] == 1), -1)


def is_palindrome(s):
    """Alphanumeric characters only, case-insensitive. O(n) with two pointers."""
    i, j = 0, len(s) - 1
    while i < j:
        if not s[i].isalnum():
            i += 1
        elif not s[j].isalnum():
            j -= 1
        elif s[i].lower() != s[j].lower():
            return False
        else:
            i, j = i + 1, j - 1
    return True


def subarray_sum_equals_k(nums, k):
    """Number of contiguous subarrays summing to k. O(n) with prefix sums in a hashmap."""
    count, pre, seen = 0, 0, Counter({0: 1})
    for x in nums:
        pre += x
        count += seen[pre - k]
        seen[pre] += 1
    return count


def dedupe_keep_latest(records, key, ts):
    """Data-engineering classic: keep the latest record per key (like ROW_NUMBER() ... = 1). O(n)."""
    best = {}
    for r in records:
        k = r[key]
        if k not in best or r[ts] > best[k][ts]:
            best[k] = r
    return list(best.values())

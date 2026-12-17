"""Two pointers and sliding window."""
from collections import Counter, deque


def pair_sum_sorted(sorted_nums, target):
    """Two values in a SORTED list that add to target (indices), or None. O(n), O(1) space."""
    i, j = 0, len(sorted_nums) - 1
    while i < j:
        s = sorted_nums[i] + sorted_nums[j]
        if s == target:
            return i, j
        if s < target:
            i += 1
        else:
            j -= 1
    return None


def three_sum(nums):
    """All unique triplets summing to 0, each sorted, list sorted. O(n^2)."""
    nums, out = sorted(nums), []
    for i in range(len(nums) - 2):
        if i and nums[i] == nums[i - 1]:
            continue
        lo, hi = i + 1, len(nums) - 1
        while lo < hi:
            s = nums[i] + nums[lo] + nums[hi]
            if s < 0:
                lo += 1
            elif s > 0:
                hi -= 1
            else:
                out.append((nums[i], nums[lo], nums[hi]))
                lo += 1
                while lo < hi and nums[lo] == nums[lo - 1]:
                    lo += 1
    return out


def max_water(heights):
    """Container with most water: max (j - i) * min(h[i], h[j]). O(n) with two pointers."""
    i, j, best = 0, len(heights) - 1, 0
    while i < j:
        best = max(best, (j - i) * min(heights[i], heights[j]))
        if heights[i] < heights[j]:
            i += 1
        else:
            j -= 1
    return best


def merge_sorted(a, b):
    """Merge two sorted lists (the merge step of merge sort, and of a sort-merge join). O(n + m)."""
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i]); i += 1
        else:
            out.append(b[j]); j += 1
    return out + a[i:] + b[j:]


def remove_duplicates_sorted(nums):
    """In-place dedup of a sorted list; returns the new length. O(n), O(1) space."""
    if not nums:
        return 0
    w = 1
    for r in range(1, len(nums)):
        if nums[r] != nums[w - 1]:
            nums[w] = nums[r]
            w += 1
    return w


def max_sum_window(nums, k):
    """Largest sum of k consecutive values (e.g. busiest k-minute window). O(n) fixed window."""
    if len(nums) < k:
        return None
    s = best = sum(nums[:k])
    for i in range(k, len(nums)):
        s += nums[i] - nums[i - k]
        best = max(best, s)
    return best


def longest_unique_substring(s):
    """Length of the longest substring without repeating characters. O(n) variable window."""
    last, start, best = {}, 0, 0
    for i, ch in enumerate(s):
        if ch in last and last[ch] >= start:
            start = last[ch] + 1
        last[ch] = i
        best = max(best, i - start + 1)
    return best


def min_window_containing(s, t):
    """Shortest substring of s containing all characters of t (with counts), or ''. O(n)."""
    need, missing = Counter(t), len(t)
    best, i = (0, float("inf")), 0
    for j, ch in enumerate(s, 1):
        if need[ch] > 0:
            missing -= 1
        need[ch] -= 1
        if missing == 0:
            while need[s[i]] < 0:
                need[s[i]] += 1
                i += 1
            if j - i < best[1] - best[0]:
                best = (i, j)
            need[s[i]] += 1
            missing += 1
            i += 1
    return "" if best[1] == float("inf") else s[best[0]:best[1]]


def sliding_window_max(nums, k):
    """Max of every window of size k. O(n) with a monotonic deque."""
    dq, out = deque(), []
    for i, x in enumerate(nums):
        while dq and nums[dq[-1]] <= x:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - k:
            dq.popleft()
        if i >= k - 1:
            out.append(nums[dq[0]])
    return out


def events_in_last_n_seconds(timestamps, n):
    """For each event (sorted times), how many events happened in (t - n, t]. O(n) sliding window, like a rate limiter."""
    out, i = [], 0
    for j, t in enumerate(timestamps):
        while timestamps[i] <= t - n:
            i += 1
        out.append(j - i + 1)
    return out

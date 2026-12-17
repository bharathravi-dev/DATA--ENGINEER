"""Sorting and binary search."""
import bisect


def merge_sort(nums):
    """Stable O(n log n) sort; the idea behind external sorts and Spark's sort-merge join."""
    if len(nums) <= 1:
        return list(nums)
    mid = len(nums) // 2
    a, b = merge_sort(nums[:mid]), merge_sort(nums[mid:])
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i]); i += 1
        else:
            out.append(b[j]); j += 1
    return out + a[i:] + b[j:]


def binary_search(sorted_nums, target):
    """Index of target or -1. O(log n)."""
    lo, hi = 0, len(sorted_nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if sorted_nums[mid] == target:
            return mid
        if sorted_nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def first_at_or_after(sorted_times, t):
    """Lower bound: first index with value >= t (len if none). What partition pruning and as-of joins rely on."""
    lo, hi = 0, len(sorted_times)
    while lo < hi:
        mid = (lo + hi) // 2
        if sorted_times[mid] < t:
            lo = mid + 1
        else:
            hi = mid
    return lo


def search_rotated(nums, target):
    """Search a sorted list rotated at an unknown pivot. O(log n)."""
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[lo] <= nums[mid]:
            if nums[lo] <= target < nums[mid]:
                hi = mid - 1
            else:
                lo = mid + 1
        else:
            if nums[mid] < target <= nums[hi]:
                lo = mid + 1
            else:
                hi = mid - 1
    return -1


def min_capacity_to_ship(weights, days):
    """Binary search on the answer: smallest capacity that ships all orders in order within `days`. O(n log sum)."""
    def days_needed(cap):
        d, cur = 1, 0
        for w in weights:
            if cur + w > cap:
                d, cur = d + 1, 0
            cur += w
        return d
    lo, hi = max(weights), sum(weights)
    while lo < hi:
        mid = (lo + hi) // 2
        if days_needed(mid) <= days:
            hi = mid
        else:
            lo = mid + 1
    return lo


def merge_intervals(intervals):
    """Merge overlapping [start, end] intervals (e.g. a rider's online periods). O(n log n)."""
    out = []
    for s, e in sorted(intervals):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def kth_largest(nums, k):
    """k-th largest with a min-heap of size k. O(n log k)."""
    import heapq
    h = []
    for x in nums:
        heapq.heappush(h, x)
        if len(h) > k:
            heapq.heappop(h)
    return h[0]


def as_of_lookup(change_times, values, t):
    """Value in effect at time t given sorted change times (SCD2 point-in-time lookup). O(log n)."""
    i = bisect.bisect_right(change_times, t) - 1
    return values[i] if i >= 0 else None

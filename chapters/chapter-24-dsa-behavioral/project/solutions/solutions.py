"""Checked solutions for selected Chapter 24 exercises (1, 3, 5, 7, 9, 11), each verified against brute force.
Run: python solutions/solutions.py"""
import itertools
import random
from collections import Counter
from datetime import date, timedelta

R = random.Random(7)


def title(s):
    print(f"\n== {s} ==")


# ---- Exercise 1: move zeroes in place, keep order ----
def move_zeroes(nums):
    w = 0
    for r in range(len(nums)):
        if nums[r] != 0:
            nums[w], nums[r] = nums[r], nums[w]
            w += 1
    return nums


title("exercise 1: move zeroes")
for _ in range(200):
    c = [R.choice([0, 0, 1, 2, 3]) for _ in range(R.randint(0, 12))]
    assert move_zeroes(list(c)) == [x for x in c if x] + [0] * c.count(0)
print("  ", move_zeroes([0, 1, 0, 3, 12]), " O(n), O(1) space, two pointers")


# ---- Exercise 3: best time to buy and sell once ----
def max_profit(prices):
    lo, best = float("inf"), 0
    for p in prices:
        lo = min(lo, p)
        best = max(best, p - lo)
    return best


title("exercise 3: best time to buy and sell")
for _ in range(200):
    c = [R.randint(1, 50) for _ in range(R.randint(0, 15))]
    assert max_profit(c) == max([0] + [c[j] - c[i] for i, j in itertools.combinations(range(len(c)), 2)])
print("  ", max_profit([7, 1, 5, 3, 6, 4]), " O(n): track the minimum so far")


# ---- Exercise 5: longest repeating character replacement ----
def character_replacement(s, k):
    count, left, top, best = Counter(), 0, 0, 0
    for right, ch in enumerate(s):
        count[ch] += 1
        top = max(top, count[ch])
        while right - left + 1 - top > k:
            count[s[left]] -= 1
            left += 1
        best = max(best, right - left + 1)
    return best


title("exercise 5: longest repeating character replacement")
for _ in range(200):
    s = "".join(R.choice("AB") for _ in range(R.randint(0, 12)))
    k = R.randint(0, 3)
    brute = max((j - i for i in range(len(s)) for j in range(i + 1, len(s) + 1)
                 if (j - i) - max(Counter(s[i:j]).values()) <= k), default=0)
    assert character_replacement(s, k) == brute
print("  ", character_replacement("AABABBA", 1), " O(n) sliding window; top count never needs to decrease")


# ---- Exercise 7: meeting rooms II (rider shifts needing a bag) ----
def min_rooms(intervals):
    import heapq
    ends = []
    for s, e in sorted(intervals):
        if ends and ends[0] <= s:
            heapq.heapreplace(ends, e)
        else:
            heapq.heappush(ends, e)
    return len(ends)


title("exercise 7: meeting rooms II")
for _ in range(200):
    iv = [(a, a + R.randint(1, 5)) for a in (R.randint(0, 20) for _ in range(R.randint(0, 10)))]
    brute = max((sum(1 for s, e in iv if s <= t < e) for t in range(30)), default=0)
    assert min_rooms(iv) == brute
print("  ", min_rooms([(0, 30), (5, 10), (15, 20)]), " O(n log n): heap of end times")


# ---- Exercise 9: users active on 3+ consecutive days ----
def active_streak(events, n=3):
    days = {}
    for u, d in events:
        days.setdefault(u, set()).add(d)
    out = []
    for u, ds in days.items():
        if any(all(d + timedelta(i) in ds for i in range(n)) for d in ds if d - timedelta(1) not in ds):
            out.append(u)
    return sorted(out)


title("exercise 9: users active 3 consecutive days")
base = date(2026, 3, 1)
for _ in range(100):
    ev = [(R.choice("abc"), base + timedelta(R.randint(0, 9))) for _ in range(R.randint(0, 15))]
    brute = sorted({u for u, _ in ev if any({base + timedelta(i + j) for j in range(3)} <= {d for v, d in ev if v == u} for i in range(10))})
    assert active_streak(ev) == brute
print("   SQL twin: day - ROW_NUMBER() OVER (PARTITION BY user ORDER BY day) is constant within a streak (gaps and islands)")


# ---- Exercise 11: external merge of sorted chunks with bounded memory ----
def external_sort(values, chunk=4):
    import heapq
    runs = [sorted(values[i:i + chunk]) for i in range(0, len(values), chunk)]   # each run 'fits in memory'
    return list(heapq.merge(*runs))                                               # k-way merge, streaming


title("exercise 11: external sort")
for _ in range(100):
    v = [R.randint(0, 99) for _ in range(R.randint(0, 40))]
    assert external_sort(v) == sorted(v)
print("   sort chunks that fit in memory, write them as runs, k-way merge with a heap: how Spark spills sorts to disk")
print("\nall checked solutions passed")

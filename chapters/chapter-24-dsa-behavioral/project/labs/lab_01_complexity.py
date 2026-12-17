"""Lab 01: why Big-O matters even in 'just a script'. Time the brute-force and optimal versions of three
problems as n grows, and see the curves you'd otherwise only read about."""
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsa import arrays_hashing as ah  # noqa: E402
from dsa import two_pointers_window as tp  # noqa: E402


def t(fn, *a):
    s = time.perf_counter()
    fn(*a)
    return time.perf_counter() - s


def dup_brute(xs):
    return any(xs[i] == xs[j] for i in range(len(xs)) for j in range(i + 1, len(xs)))


def window_brute(xs, k):
    return max(sum(xs[i:i + k]) for i in range(len(xs) - k + 1))


def two_sum_brute(xs, target):
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            if xs[i] + xs[j] == target:
                return i, j
    return None


rnd = random.Random(1)
print(f"{'n':>8} | {'has_duplicate O(n^2)':>21} {'set O(n)':>10} | {'window k=500 O(nk)':>19} {'sliding O(n)':>13} | {'two_sum O(n^2)':>15} {'hashmap O(n)':>13}")
for n in (500, 2_000, 8_000):
    xs = rnd.sample(range(10 * n), n)                      # no duplicates, no pair: worst case for both
    row = [t(dup_brute, xs), t(ah.has_duplicate, xs), t(window_brute, xs, 500), t(tp.max_sum_window, xs, 500),
           t(two_sum_brute, xs, -1), t(ah.two_sum, xs, -1)]
    print(f"{n:>8,} | {row[0]:>20.3f}s {row[1]:>9.4f}s | {row[2]:>18.3f}s {row[3]:>12.4f}s | {row[4]:>14.3f}s {row[5]:>12.4f}s")
print("\nEach 4x increase in n makes the O(n^2) columns ~16x slower and the O(n) columns ~4x slower.")
print("At 8,000 rows the difference is seconds; at 8 million (a modest Spark partition) O(n^2) never finishes.")
print("The same thinking explains Spark: a cross join is O(n*m); a hash join is O(n+m); a sort is O(n log n).")

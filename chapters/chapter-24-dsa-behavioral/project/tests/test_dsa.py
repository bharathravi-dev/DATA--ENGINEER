"""Every solution is checked against a brute-force version on random inputs, plus edge cases."""
import itertools
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsa import arrays_hashing as ah  # noqa: E402
from dsa import data_engineering as de  # noqa: E402
from dsa import sorting_search as ss  # noqa: E402
from dsa import stacks_queues as sq  # noqa: E402
from dsa import two_pointers_window as tp  # noqa: E402

R = random.Random(24)
CASES = [[R.randint(-20, 20) for _ in range(R.randint(0, 25))] for _ in range(300)]


def test_two_sum():
    for c in CASES:
        t = R.randint(-30, 30)
        res = ah.two_sum(c, t)
        brute = any(c[i] + c[j] == t for i, j in itertools.combinations(range(len(c)), 2))
        assert (res is not None) == brute
        if res:
            i, j = res
            assert i < j and c[i] + c[j] == t


def test_hashing_basics():
    assert ah.has_duplicate([3, 1, 3]) and not ah.has_duplicate([1, 2, 3]) and not ah.has_duplicate([])
    assert ah.is_anagram("Dirty Room", "dormitory") and not ah.is_anagram("ab", "abb")
    assert ah.group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]) == [["eat", "tea", "ate"], ["tan", "nat"], ["bat"]]
    assert ah.top_k_frequent(["pune", "delhi", "pune", "mumbai", "delhi", "pune"], 2) == ["pune", "delhi"]
    assert ah.first_unique_char("foodrun") == 0 and ah.first_unique_char("aabb") == -1
    assert ah.is_palindrome("A man, a plan, a canal: Panama") and not ah.is_palindrome("race a car")


def test_product_except_self_and_subarray_sums():
    for c in CASES:
        if not c:
            continue
        brute = []
        for i in range(len(c)):
            p = 1
            for j, x in enumerate(c):
                if j != i:
                    p *= x
            brute.append(p)
        assert ah.product_except_self(c) == brute
        k = R.randint(-10, 10)
        assert ah.subarray_sum_equals_k(c, k) == sum(1 for i in range(len(c)) for j in range(i + 1, len(c) + 1) if sum(c[i:j]) == k)


def test_longest_consecutive():
    for c in CASES:
        s = set(c)
        brute = max((next(n for n in itertools.count(1) if x + n not in s) for x in s), default=0)
        assert ah.longest_consecutive(c) == brute


def test_dedupe_keep_latest():
    rows = [{"id": 1, "ts": 1, "v": "a"}, {"id": 1, "ts": 3, "v": "c"}, {"id": 2, "ts": 1, "v": "x"}, {"id": 1, "ts": 2, "v": "b"}]
    assert sorted((r["id"], r["v"]) for r in ah.dedupe_keep_latest(rows, "id", "ts")) == [(1, "c"), (2, "x")]


def test_two_pointers():
    for c in CASES:
        s = sorted(c)
        t = R.randint(-30, 30)
        res = tp.pair_sum_sorted(s, t)
        assert (res is not None) == any(s[i] + s[j] == t for i, j in itertools.combinations(range(len(s)), 2))
        assert tp.three_sum(c) == sorted({tuple(sorted(x)) for x in itertools.combinations(c, 3) if sum(x) == 0})
        h = [abs(x) for x in c]
        assert tp.max_water(h) == max(((j - i) * min(h[i], h[j]) for i, j in itertools.combinations(range(len(h)), 2)), default=0)
        b = sorted(R.sample(range(-50, 50), R.randint(0, 10)))
        assert tp.merge_sorted(s, b) == sorted(s + b)
        arr = list(s)
        n = tp.remove_duplicates_sorted(arr)
        assert arr[:n] == sorted(set(s))


def test_windows():
    for c in CASES:
        k = R.randint(1, 5)
        brute = max((sum(c[i:i + k]) for i in range(len(c) - k + 1)), default=None)
        assert tp.max_sum_window(c, k) == brute
        if len(c) >= k:
            assert tp.sliding_window_max(c, k) == [max(c[i:i + k]) for i in range(len(c) - k + 1)]
    for s in ["abcabcbb", "bbbbb", "pwwkew", "", "dvdf"]:
        brute = max((j - i for i in range(len(s) + 1) for j in range(i, len(s) + 1) if len(set(s[i:j])) == j - i), default=0)
        assert tp.longest_unique_substring(s) == brute
    assert tp.min_window_containing("ADOBECODEBANC", "ABC") == "BANC" and tp.min_window_containing("a", "aa") == ""
    ts = sorted(R.randint(0, 100) for _ in range(50))
    assert tp.events_in_last_n_seconds(ts, 10) == [sum(1 for u in ts[:j + 1] if u > t - 10) for j, t in enumerate(ts)]


def test_sorting_and_search():
    for c in CASES:
        assert ss.merge_sort(c) == sorted(c)
        s = sorted(set(c))
        t = R.randint(-25, 25)
        assert ss.binary_search(s, t) == (s.index(t) if t in s else -1)
        assert ss.first_at_or_after(sorted(c), t) == next((i for i, x in enumerate(sorted(c)) if x >= t), len(c))
        if s:
            r = R.randint(0, len(s) - 1)
            rot = s[r:] + s[:r]
            assert ss.search_rotated(rot, t) == (rot.index(t) if t in rot else -1)
            assert ss.kth_largest(c, 1) == max(c)
    w = [3, 2, 2, 4, 1, 4]
    assert ss.min_capacity_to_ship(w, 3) == 6
    assert ss.merge_intervals([[1, 3], [8, 10], [2, 6], [15, 18], [6, 7]]) == [[1, 7], [8, 10], [15, 18]]
    assert ss.as_of_lookup([1, 5, 9], ["silver", "gold", "platinum"], 6) == "gold" and ss.as_of_lookup([1], ["a"], 0) is None


def test_stacks_queues():
    assert sq.valid_brackets("{[()()]}") and not sq.valid_brackets("([)]") and not sq.valid_brackets("((")
    t = [73, 74, 75, 71, 69, 72, 76, 73]
    assert sq.daily_temperatures(t) == [1, 1, 4, 2, 1, 1, 0, 0]
    assert sq.eval_rpn(["2", "1", "+", "3", "*"]) == 9 and sq.eval_rpn(["4", "13", "5", "/", "+"]) == 6 and sq.eval_rpn(["7", "-2", "/"]) == -3
    m = sq.MinStack()
    for x in [5, 3, 7, 3]:
        m.push(x)
    assert m.get_min() == 3 and m.pop() == 3 and m.get_min() == 3 and m.pop() == 7 and m.pop() == 3 and m.get_min() == 5
    q = sq.QueueFromStacks()
    for x in range(5):
        q.push(x)
    assert [q.pop() for _ in range(3)] == [0, 1, 2]
    assert sq.simplify_path("/home//foodrun/../data/./x/") == "/home/data/x"
    lists = [sorted(R.sample(range(100), 8)) for _ in range(5)]
    assert sq.merge_k_sorted(lists) == sorted(sum(lists, []))
    deps = {"silver": ["bronze"], "gold": ["silver", "dims"], "bronze": [], "dims": []}
    assert sq.task_order_bfs(deps) == ["bronze", "dims", "silver", "gold"]
    with pytest.raises(ValueError):
        sq.task_order_bfs({"a": ["b"], "b": ["a"]})


def test_data_engineering_problems():
    ev = [("u1", "2026-03-05T10:00:00"), ("u1", "2026-03-05T10:20:00"), ("u1", "2026-03-05T11:00:00"), ("u2", "2026-03-05T09:00:00")]
    s = de.sessionize(ev, 30)
    assert [n for _, _, n in s["u1"]] == [2, 1] and len(s["u2"]) == 1
    rows = [{"city": c, "amt": a} for c, a in [("Pune", 5), ("Pune", 9), ("Delhi", 3), ("Pune", 7), ("Delhi", 8)]]
    top = de.top_n_per_group(rows, "city", "amt", 2)
    assert [r["amt"] for r in top["Pune"]] == [9, 7] and [r["amt"] for r in top["Delhi"]] == [8, 3]
    assert de.running_total([1, 2, 3]) == [1, 3, 6]
    left = [{"rid": 1, "name": "A"}, {"rid": 2, "name": "B"}]
    right = [{"rid": 1, "amt": 10}, {"rid": 1, "amt": 20}, {"rid": 3, "amt": 5}]
    assert sorted(r["amt"] for r in de.hash_join(right, left, "rid")) == [10, 20]
    p = de.parse_log_line('2026-03-05T19:02:11Z level=ERROR job=orders_silver msg="disk full on /data"')
    assert p == {"ts": "2026-03-05T19:02:11Z", "level": "ERROR", "job": "orders_silver", "msg": "disk full on /data"}
    h = de.scd2_apply({"c1": "silver"}, [("c1", "gold", 5), ("c1", "gold", 6), ("c2", "silver", 7)])
    assert ("c1", "silver", None, 5) in h and ("c1", "gold", 5, None) in h and ("c2", "silver", 7, None) in h and len(h) == 3

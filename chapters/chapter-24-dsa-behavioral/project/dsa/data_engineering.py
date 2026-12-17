"""Coding problems data engineering interviews actually ask: the SQL patterns, in plain Python."""
from collections import defaultdict
from datetime import datetime, timedelta


def sessionize(events, gap_minutes=30):
    """events: (user, iso_ts) unsorted. Returns {user: [(session_start, session_end, n_events), ...]}.
    A new session starts after a gap longer than gap_minutes. O(n log n)."""
    by_user = defaultdict(list)
    for u, ts in events:
        by_user[u].append(datetime.fromisoformat(ts))
    out = {}
    for u, times in by_user.items():
        times.sort()
        sessions, start, prev, n = [], times[0], times[0], 1
        for t in times[1:]:
            if t - prev > timedelta(minutes=gap_minutes):
                sessions.append((start, prev, n))
                start, n = t, 0
            prev, n = t, n + 1
        sessions.append((start, prev, n))
        out[u] = sessions
    return out


def top_n_per_group(rows, group, value, n):
    """Like ROW_NUMBER() OVER (PARTITION BY group ORDER BY value DESC) <= n. O(N log n) with small heaps."""
    import heapq
    heaps = defaultdict(list)
    for i, r in enumerate(rows):
        h = heaps[r[group]]
        item = (r[value], -i, r)                          # ties: earlier row wins
        if len(h) < n:
            heapq.heappush(h, item)
        else:
            heapq.heappushpop(h, item)
    return {g: [r for _, _, r in sorted(h, key=lambda x: (-x[0], -x[1]))] for g, h in heaps.items()}


def running_total(values):
    """SUM() OVER (ORDER BY ...) as a list."""
    out, s = [], 0
    for v in values:
        s += v
        out.append(s)
    return out


def hash_join(left, right, key):
    """Inner join two lists of dicts on key: build a hash table on the smaller side, probe with the other. O(n + m)."""
    small, big, swap = (left, right, False) if len(left) <= len(right) else (right, left, True)
    table = defaultdict(list)
    for r in small:
        table[r[key]].append(r)
    out = []
    for r in big:
        for m in table.get(r[key], []):
            out.append({**r, **m} if swap else {**m, **r})
    return out


def parse_log_line(line):
    """'2026-03-05T19:02:11Z level=ERROR job=orders_silver msg="disk full"' -> dict. Handles quoted values."""
    ts, _, rest = line.partition(" ")
    out, i = {"ts": ts}, 0
    while i < len(rest):
        eq = rest.index("=", i)
        k = rest[i:eq].strip()
        if rest[eq + 1] == '"':
            end = rest.index('"', eq + 2)
            out[k], i = rest[eq + 2:end], end + 1
        else:
            end = rest.find(" ", eq)
            end = len(rest) if end == -1 else end
            out[k], i = rest[eq + 1:end], end
        while i < len(rest) and rest[i] == " ":
            i += 1
    return out


def scd2_apply(current, changes):
    """current: {key: value}; changes: [(key, value, ts)] sorted by ts. Returns history rows
    (key, value, valid_from, valid_to) with valid_to None for current rows."""
    hist, open_rows = [], {k: (v, None) for k, v in current.items()}
    for k, v, ts in changes:
        if k in open_rows and open_rows[k][0] == v:
            continue                                     # no actual change
        if k in open_rows:
            ov, start = open_rows[k]
            hist.append((k, ov, start, ts))
        open_rows[k] = (v, ts)
    return hist + [(k, v, s, None) for k, (v, s) in open_rows.items()]

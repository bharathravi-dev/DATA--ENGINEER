"""Lab 10 (scenario 10): full load vs incremental load. A source table changes every day (inserts, updates,
deletes, and an update that forgot to bump updated_at). Compare full reload, watermark incremental
(updated_at > last), and CDC: correctness and rows read."""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402

from common import title  # noqa: E402

rnd = random.Random(10)
src = duckdb.connect()
src.execute("CREATE TABLE customers (id INT PRIMARY KEY, city TEXT, tier TEXT, updated_at TIMESTAMP)")
t0 = datetime(2026, 3, 1)
src.executemany("INSERT INTO customers VALUES (?, ?, 'silver', ?)", [(i, rnd.choice(["Pune", "Delhi", "Mumbai"]), t0) for i in range(1, 100_001)])
cdc_log = []


def day_of_changes(d):
    ts = t0 + timedelta(days=d)
    nxt = src.execute("SELECT max(id) + 1 FROM customers").fetchone()[0]
    for i in range(nxt, nxt + 500):                                            # 500 new customers
        src.execute("INSERT INTO customers VALUES (?, 'Pune', 'silver', ?)", [i, ts]); cdc_log.append(("c", i, d))
    for i in rnd.sample(range(1, nxt), 1_000):                                 # 1,000 updates
        src.execute("UPDATE customers SET tier = 'gold', updated_at = ? WHERE id = ?", [ts, i]); cdc_log.append(("u", i, d))
    for i in rnd.sample(range(1, nxt), 50):                                    # 50 hard deletes
        src.execute("DELETE FROM customers WHERE id = ?", [i]); cdc_log.append(("d", i, d))
    for i in rnd.sample(range(1, nxt), 20):                                    # 20 updates by a script that forgot updated_at
        src.execute("UPDATE customers SET city = 'Hyderabad' WHERE id = ?", [i]); cdc_log.append(("u", i, d))


def snapshot():
    return {r[0]: r[1:3] for r in src.execute("SELECT id, city, tier FROM customers").fetchall()}


full, inc, cdc = snapshot(), snapshot(), snapshot()
read = {"full": 0, "incremental": 0, "cdc": 0}
last_wm = t0
for d in range(1, 8):
    day_of_changes(d)
    # full reload: read everything, replace target
    full = snapshot(); read["full"] += len(full)
    # watermark incremental: read rows with updated_at > last watermark, upsert
    rows = src.execute("SELECT id, city, tier, updated_at FROM customers WHERE updated_at > ?", [last_wm]).fetchall()
    for i, c, t, u in rows:
        inc[i] = (c, t)
    last_wm = max([last_wm] + [r[3] for r in rows]); read["incremental"] += len(rows)
    # CDC: apply the day's change events (deletes included); the log carries the full row image
    cur = snapshot()
    for op, i, dd in cdc_log:
        if dd != d:
            continue
        read["cdc"] += 1
        if op == "d":
            cdc.pop(i, None)
        elif i in cur:
            cdc[i] = cur[i]

truth = snapshot()


def wrong(t):
    return sum(1 for i in set(t) | set(truth) if t.get(i) != truth.get(i))


title("after 7 days of changes on a 100k-row table")
print(f"  {'method':22s} {'rows read':>12s} {'rows wrong':>11s}")
for name, tbl in [("full reload", full), ("incremental (updated_at)", inc), ("CDC (log-based)", cdc)]:
    key = {"full reload": "full", "incremental (updated_at)": "incremental", "CDC (log-based)": "cdc"}[name]
    print(f"  {name:22s} {read[key]:>12,} {wrong(tbl):>11,}")
ghost = sum(1 for i in inc if i not in truth)
print(f"  incremental: {ghost} deleted customers still present, plus updates without a new updated_at were missed")
assert wrong(full) == 0 and wrong(cdc) == 0 and wrong(inc) > 0

title("when to use which")
for line in ["Full load: small tables (dimensions up to a few million rows), sources without reliable change tracking,",
             "  or as a periodic 'reset' that catches whatever incremental missed (e.g. weekly full + daily incremental).",
             "Incremental by watermark: append-only facts (events, orders by created_at); trustworthy updated_at;",
             "  add soft deletes at the source or a periodic full compare of keys to catch deletes.",
             "CDC: large, frequently updated tables where deletes and every change matter; costs more to run.",
             "Always reconcile counts with the source to catch drift whichever method you pick."]:
    print("  " + line)

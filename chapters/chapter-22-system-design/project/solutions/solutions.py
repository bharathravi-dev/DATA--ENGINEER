"""Checked solutions for selected Chapter 22 exercises (2, 6, 9, 12, 16). Run: python solutions/solutions.py"""
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import click_events, day, title  # noqa: E402
from sizing import Workload, human_bytes  # noqa: E402

# ---- Exercise 2: size rider GPS pings ----
title("exercise 2: rider GPS pings")
riders, ping_s, hours = 300_000, 4, 14
eps_peak = riders * 0.6 / ping_s                         # 60% of riders online at peak, one ping every 4 s
per_day = riders * 0.35 * hours * 3600 / ping_s          # 35% online on average over 14 operating hours
w = Workload("gps", per_day, 120, peak_factor=eps_peak / (per_day / 86_400), compression=6, retention_days=90)
print(f"  {per_day / 1e9:.2f}B pings/day, peak {eps_peak:,.0f}/s, {human_bytes(w.raw_per_day)} raw/day, "
      f"{human_bytes(w.stored_total())} for 90 days, {w.kafka_partitions()} partitions at 5 MB/s")
assert round(eps_peak) == 45_000 and round(per_day / 1e6) == 1_323

# ---- Exercise 6: hopping windows (5 minutes, every 1 minute) ----
title("exercise 6: hopping windows vs brute force")
ev = click_events(5_000, day(1).replace(hour=20), seed=3)


def hopping(events, size=5, hop=1):
    out = Counter()
    for e in events:
        m = e[4].replace(second=0, microsecond=0)
        for k in range(size // hop):                      # each event belongs to size/hop windows
            out[m - timedelta(minutes=k * hop)] += 1
    return out


hop = hopping(ev)
start = day(1).replace(hour=19, minute=56)
brute = {start + timedelta(minutes=i): sum(1 for e in ev if start + timedelta(minutes=i) <= e[4] < start + timedelta(minutes=i + 5))
         for i in range(0, 65)}
assert all(hop.get(k, 0) == v for k, v in brute.items())
print(f"  {len(brute)} window starts checked; e.g. 20:30-20:35 = {hop[day(1).replace(hour=20, minute=30)]} events")

# ---- Exercise 9: CDC with delete then re-create of the same key ----
title("exercise 9: delete then re-insert of the same id")
con = duckdb.connect()
con.execute("CREATE TABLE t (id INT PRIMARY KEY, v TEXT, _lsn BIGINT, _deleted BOOLEAN)")
log = [(1, "c", 7, "a"), (2, "u", 7, "b"), (3, "d", 7, None), (4, "c", 7, "again")]
for batch in ([log[3], log[1]], [log[0], log[2]]):       # out of order across batches
    df = pd.DataFrame(batch, columns=["lsn", "op", "id", "v"]).sort_values("lsn").drop_duplicates("id", keep="last")
    con.register("b", df)
    con.execute("""MERGE INTO t USING b ON t.id = b.id
                   WHEN MATCHED AND b.lsn > t._lsn THEN UPDATE SET v = b.v, _lsn = b.lsn, _deleted = (b.op = 'd')
                   WHEN NOT MATCHED THEN INSERT VALUES (b.id, b.v, b.lsn, b.op = 'd')""")
    con.unregister("b")
row = con.execute("SELECT v, _lsn, _deleted FROM t WHERE id = 7").fetchone()
print(f"  final row for id 7: {row}  (the re-insert at LSN 4 wins; the older delete at LSN 3 arriving later is ignored)")
assert row == ("again", 4, False)

# ---- Exercise 12: point-in-time lookup in an SCD2 dimension ----
title("exercise 12: point-in-time lookup")
dim = [("c1", "silver", datetime(2000, 1, 1), datetime(2026, 3, 10)), ("c1", "gold", datetime(2026, 3, 10), datetime(9999, 12, 31))]


def tier_at(cust, ts):
    return next(t for c, t, f, to in dim if c == cust and f <= ts < to)


assert tier_at("c1", datetime(2026, 3, 9, 23)) == "silver" and tier_at("c1", datetime(2026, 3, 10)) == "gold"
print("  half-open ranges [valid_from, valid_to): an order at 03-10 00:00 is gold, 03-09 23:00 is silver; no gaps, no overlaps")

# ---- Exercise 16: locate the bad rows inside a mismatched partition ----
title("exercise 16: drill down from a partition hash to the rows")
src = pd.DataFrame({"id": range(1000), "amount": [round(i * 1.1, 2) for i in range(1000)]})
dst = src.copy()
dst.loc[[17, 512], "amount"] += 0.01
con = duckdb.connect()
con.register("s", src)
con.register("d", dst)
buckets = con.execute("""SELECT s.b FROM (SELECT id % 32 b, bit_xor(hash(id, amount)) h FROM s GROUP BY 1) s
                         JOIN (SELECT id % 32 b, bit_xor(hash(id, amount)) h FROM d GROUP BY 1) d USING (b)
                         WHERE s.h <> d.h ORDER BY 1""").fetchall()
rows = con.execute(f"""SELECT s.id FROM s JOIN d USING (id) WHERE s.amount <> d.amount AND s.id % 32 IN
                       ({",".join(str(b[0]) for b in buckets)}) ORDER BY 1""").fetchall()
print(f"  mismatched hash buckets {[b[0] for b in buckets]} -> rows {[r[0] for r in rows]}")
assert [r[0] for r in rows] == [17, 512]
print("\nall checked solutions passed")

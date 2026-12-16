"""Lab 08: Bigtable row-key design, on the Bigtable emulator.

Bigtable sorts rows by key and splits the key space into tablets served by nodes.
The row key is the only index, so it decides both how fast you read and whether
writes spread across nodes.

1. Write app events with key  customer#<id>#<reverse timestamp>
2. "Latest 5 events for customer 42" = one prefix scan, newest first, no sorting
3. Hotspotting: where 2,000 writes from one busy minute land, for three key designs,
   with the table split into 4 tablets
"""
from __future__ import annotations

import hashlib
import random
import sys
from bisect import bisect_right
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import PROJECT  # noqa: E402
from google.cloud import bigtable  # noqa: E402
from google.cloud.bigtable import column_family, row_set  # noqa: E402

MAX_TS = 10 ** 10
EVENTS = ["app_open", "view_menu", "add_to_cart", "checkout", "order_placed"]


def key_customer_first(cid: int, ts: int) -> bytes:
    return f"customer#{cid:06d}#{MAX_TS - ts:010d}".encode()


def salt(cid: int, buckets: int = 4) -> int:
    return int(hashlib.md5(str(cid).encode()).hexdigest(), 16) % buckets


def main() -> dict:
    client = bigtable.Client(project=PROJECT, admin=True)
    instance = client.instance("foodrun")
    table = instance.table("app_events")
    if table.exists():
        table.delete()
    table.create(column_families={"e": column_family.MaxVersionsGCRule(1)})

    rnd = random.Random(8)
    base = 1_796_133_600
    rows, written = [], []
    for k in range(3000):
        cid, ts = rnd.randint(1, 300), base + k
        ev = rnd.choice(EVENTS)
        r = table.direct_row(key_customer_first(cid, ts))
        r.set_cell("e", "name", ev)
        r.set_cell("e", "ts", str(ts))
        rows.append(r)
        written.append((cid, ts, ev))
    table.mutate_rows(rows)
    print(f"1) wrote {len(rows)} events, key = customer#<id>#<{MAX_TS} - unix_ts>")

    rs = row_set.RowSet()
    rs.add_row_range_with_prefix("customer#000042#")
    got = [(r.row_key.decode(), r.cells["e"][b"name"][0].value.decode()) for r in table.read_rows(row_set=rs, limit=5)]
    expected = sorted([w for w in written if w[0] == 42], key=lambda w: -w[1])[:5]
    print("2) latest 5 events for customer 42 (one prefix scan, already newest-first):")
    for k, ev in got:
        print(f"     {k}  {ev}")
    ok = [ev for _, ev in got] == [w[2] for w in expected]
    print(f"   matches the newest 5 in Python: {ok}")

    print("\n3) 2,000 writes in one busy minute, table split into 4 tablets (by key range):")
    minute = [(rnd.randint(1, 300_000), base + 3600 + i * 0.03) for i in range(2000)]
    designs = {
        "timestamp first   ts#customer": lambda c, t: f"{int(t):010d}#{c:06d}",
        "customer first    customer#rev_ts": lambda c, t: f"customer#{c:06d}#{MAX_TS - int(t):010d}",
        "hashed prefix     h(c)%4#customer#rev_ts": lambda c, t: f"{salt(c)}#{c:06d}#{MAX_TS - int(t):010d}",
    }
    spread = {}
    for name, f in designs.items():
        # split points from a day of history: Bigtable splits where data and load are
        hist = sorted(f(rnd.randint(1, 300_000), base + rnd.randint(0, 86_400)) for _ in range(20_000))
        splits = [hist[len(hist) * q // 4] for q in (1, 2, 3)]
        load = Counter(bisect_right(splits, f(c, t)) for c, t in minute)
        shares = [load.get(i, 0) / len(minute) for i in range(4)]
        spread[name] = shares
        print(f"   {name:42s} " + "  ".join(f"t{i}:{s:4.0%}" for i, s in enumerate(shares)))
    print("   Timestamp-first sends every write in that minute to one tablet (one node). Lead with a"
          "\n   high-cardinality id, or a hash/salt prefix when the id itself is sequential.")
    table.delete()
    return {"latest_ok": ok, "spread": spread}


if __name__ == "__main__":
    main()

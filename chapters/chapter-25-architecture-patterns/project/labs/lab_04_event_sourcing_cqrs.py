"""Lab 04 (lesson 04): event sourcing and CQRS with an SQLite event store.

1. Append-only event store with optimistic concurrency (UNIQUE(stream_id, version)).
2. Current state = fold over the events; time travel = fold up to a timestamp.
3. CQRS: two read models (projections) fed from the same events, with checkpoints.
4. A projection bug is fixed by rebuilding the read model from event 1.
5. Snapshots make rebuilding a long stream cheap.
"""
import json
import sqlite3
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import order_events, title

db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE events (position INTEGER PRIMARY KEY AUTOINCREMENT, stream_id TEXT NOT NULL, version INT NOT NULL,
                     type TEXT NOT NULL, data TEXT NOT NULL, ts TEXT NOT NULL, UNIQUE (stream_id, version));
CREATE TABLE checkpoints (projection TEXT PRIMARY KEY, position INT NOT NULL);
CREATE TABLE rm_order_status (order_id TEXT PRIMARY KEY, status TEXT, amount REAL, refunded REAL);
CREATE TABLE rm_restaurant_day (restaurant_id INT, day TEXT, net REAL, PRIMARY KEY (restaurant_id, day));
""")


class ConcurrencyError(Exception):
    pass


def append(stream_id, expected_version, typ, data, ts):
    """Write only if nobody else wrote to this stream since we read it."""
    try:
        with db:
            db.execute("INSERT INTO events (stream_id, version, type, data, ts) VALUES (?,?,?,?,?)",
                       (stream_id, expected_version + 1, typ, json.dumps(data), ts.isoformat()))
    except sqlite3.IntegrityError:
        raise ConcurrencyError(f"{stream_id}: version {expected_version + 1} already exists")


def stream_version(stream_id):
    return db.execute("SELECT COALESCE(MAX(version), 0) FROM events WHERE stream_id=?", (stream_id,)).fetchone()[0]


title("1. Load the order log into the event store")
evs = sorted(order_events(5_000, seed=41, days=1), key=lambda e: (e["event_time"], e["event_id"]))
for e in evs:
    sid = f"order-{e['order_id']}"
    append(sid, stream_version(sid), e["type"],
           dict(restaurant_id=e["restaurant_id"], amount=e["amount"]), e["event_time"])
print(f"  {db.execute('SELECT COUNT(*) FROM events').fetchone()[0]:,} events in "
      f"{db.execute('SELECT COUNT(DISTINCT stream_id) FROM events').fetchone()[0]:,} streams")

# Two support agents open the same order and both try to refund it.
refund_target = db.execute("SELECT stream_id FROM events WHERE type='delivered' "
                           "AND stream_id NOT IN (SELECT stream_id FROM events WHERE type='refunded') LIMIT 1").fetchone()[0]
v = stream_version(refund_target)
append(refund_target, v, "refunded", {"amount": 100.0}, datetime(2026, 3, 1, 23, 50))
try:
    append(refund_target, v, "refunded", {"amount": 100.0}, datetime(2026, 3, 1, 23, 50))
    print("  second refund accepted (BUG)")
except ConcurrencyError as ex:
    print(f"  agent B rejected: {ex}. Re-read the stream, see the refund, don't refund twice.")

title("2. State = fold(events); time travel = fold up to a time")


def fold(stream_id, until=None, from_state=None, from_version=0):
    state = dict(from_state or {"status": "none", "amount": 0.0, "refunded": 0.0})
    q = "SELECT version, type, data, ts FROM events WHERE stream_id=? AND version>?"
    args = [stream_id, from_version]
    if until:
        q += " AND ts<=?"
        args.append(until.isoformat())
    for version, typ, data, ts in db.execute(q + " ORDER BY version", args):
        d = json.loads(data)
        if typ == "placed":
            state.update(status="placed", amount=d["amount"])
        elif typ in ("delivered", "cancelled"):
            state["status"] = typ
        elif typ == "refunded":
            state["refunded"] += d["amount"]
        state["version"] = version
    return state


rows = db.execute("SELECT type, ts FROM events WHERE stream_id=? ORDER BY version", (refund_target,)).fetchall()
print(f"  {refund_target} history: " + ", ".join(f"{t}@{ts[11:16]}" for t, ts in rows))
print(f"  now:              {fold(refund_target)}")
placed_ts = datetime.fromisoformat(rows[0][1])
print(f"  one minute after placing: {fold(refund_target, until=placed_ts + timedelta(minutes=1))}")
print("  An audit question like 'what state was this order in at that minute?' is answered from the store,")
print("  not from backups.")

title("3. CQRS: projections build read models from the same events")


def project(name, handler, batch=500):
    pos = (db.execute("SELECT position FROM checkpoints WHERE projection=?", (name,)).fetchone() or [0])[0]
    n = 0
    while True:
        rows = db.execute("SELECT position, stream_id, type, data, ts FROM events WHERE position>? "
                          "ORDER BY position LIMIT ?", (pos, batch)).fetchall()
        if not rows:
            break
        with db:                                     # read-model write + checkpoint in one transaction
            for p, sid, typ, data, ts in rows:
                handler(sid, typ, json.loads(data), ts)
                pos = p
                n += 1
            db.execute("INSERT OR REPLACE INTO checkpoints VALUES (?,?)", (name, pos))
    return n


def order_status(sid, typ, d, ts):
    if typ == "placed":
        db.execute("INSERT OR REPLACE INTO rm_order_status VALUES (?, 'placed', ?, 0)", (sid, d["amount"]))
    elif typ in ("delivered", "cancelled"):
        db.execute("UPDATE rm_order_status SET status=? WHERE order_id=?", (typ, sid))
    elif typ == "refunded":
        db.execute("UPDATE rm_order_status SET refunded=refunded+? WHERE order_id=?", (d["amount"], sid))


def restaurant_day_buggy(sid, typ, d, ts):     # bug: refunds were ADDED instead of subtracted
    if typ in ("delivered", "refunded"):
        amt = d.get("amount") or db.execute("SELECT amount FROM rm_order_status WHERE order_id=?", (sid,)).fetchone()[0]
        db.execute("INSERT INTO rm_restaurant_day VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET net = net + excluded.net",
                   (d.get("restaurant_id", 0), ts[:10], amt))


def restaurant_day_fixed(sid, typ, d, ts):
    if typ in ("delivered", "refunded"):
        amt = d.get("amount") or db.execute("SELECT amount FROM rm_order_status WHERE order_id=?", (sid,)).fetchone()[0]
        sign = 1 if typ == "delivered" else -1
        rid = d.get("restaurant_id") or db.execute(
            "SELECT json_extract(data, '$.restaurant_id') FROM events WHERE stream_id=? AND version=1", (sid,)).fetchone()[0]
        db.execute("INSERT INTO rm_restaurant_day VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET net = net + excluded.net",
                   (rid, ts[:10], sign * amt))


print(f"  rm_order_status:   {project('order_status', order_status):,} events applied")
print(f"  rm_restaurant_day: {project('restaurant_day', restaurant_day_buggy):,} events applied")
status = dict(db.execute("SELECT status, COUNT(*) FROM rm_order_status GROUP BY status").fetchall())
print(f"  order status read model: {status}")

# eventual consistency: a new event lands; the read model lags until the projection runs
sid = "order-999999"
append(sid, 0, "placed", {"restaurant_id": 7, "amount": 450.0}, datetime(2026, 3, 1, 23, 59))
print(f"  new order written; read model has it? "
      f"{bool(db.execute('SELECT 1 FROM rm_order_status WHERE order_id=?', (sid,)).fetchone())}  "
      "<- eventual consistency")
project("order_status", order_status)
print(f"  after projection catches up? "
      f"{bool(db.execute('SELECT 1 FROM rm_order_status WHERE order_id=?', (sid,)).fetchone())}")

title("4. Fix the projection bug by rebuilding the read model")
expected = db.execute("""SELECT ROUND(SUM(CASE type WHEN 'delivered' THEN
        (SELECT json_extract(p.data,'$.amount') FROM events p WHERE p.stream_id=e.stream_id AND p.version=1)
        WHEN 'refunded' THEN -json_extract(data,'$.amount') END), 2) FROM events e
    WHERE type IN ('delivered','refunded')""").fetchone()[0]
buggy = round(db.execute("SELECT SUM(net) FROM rm_restaurant_day").fetchone()[0], 2)
with db:
    db.execute("DELETE FROM rm_restaurant_day")
    db.execute("DELETE FROM checkpoints WHERE projection='restaurant_day'")
project("restaurant_day", restaurant_day_fixed)
fixed = round(db.execute("SELECT SUM(net) FROM rm_restaurant_day").fetchone()[0], 2)
print(f"  total net revenue: buggy read model {buggy:,.2f}; rebuilt {fixed:,.2f}; from events {expected:,.2f}")
assert abs(fixed - expected) < 0.01
print("  The events were never wrong, only the view. Delete the view, replay, done.")

title("5. Snapshots for long streams")
long_sid = "rider-wallet-42"
for i in range(20_000):
    append(long_sid, i, "placed" if i == 0 else "refunded", {"restaurant_id": 0, "amount": 1.0},
           datetime(2026, 3, 1) + timedelta(seconds=i))
t = time.perf_counter()
full = fold(long_sid)
t_full = time.perf_counter() - t
snap = fold(long_sid, until=datetime(2026, 3, 1) + timedelta(seconds=19_900))   # saved earlier
t = time.perf_counter()
from_snap = fold(long_sid, from_state=snap, from_version=snap["version"])
t_snap = time.perf_counter() - t
assert from_snap == full
print(f"  fold 20,000 events: {t_full * 1000:.1f} ms; from snapshot (+100 events): {t_snap * 1000:.1f} ms; same state")

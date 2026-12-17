"""Lab 10: query-based vs log-based change data capture on the same sequence of changes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import WORK  # noqa: E402
from pipeline.cdc import SourceDB  # noqa: E402

WORK.mkdir(exist_ok=True)
db = SourceDB(WORK / "lab10_source.db")
db.insert(1, "Dosa Corner", "Pune", 4.1)
db.insert(2, "Biryani House", "Chennai", 4.4)
db.insert(3, "Pizza Planet", "Mumbai", 3.9)
print("== initial load: 3 restaurants ==")
watermark = "2026-03-01 10:00:03"          # pretend a query-based job already loaded up to here
last_lsn = 3                               # and a log-based reader up to LSN 3

print("\n== changes made in the source between two syncs ==")
db.update(1, rating=4.3)
db.update(1, rating=2.0)                   # a bad review, then...
db.update(1, rating=4.5)                   # ...corrected: two intermediate states
db.delete(3)
db.insert(4, "Momo Point", "Pune", 4.0)
for line in ["update 1 rating 4.3", "update 1 rating 2.0", "update 1 rating 4.5", "delete 3", "insert 4 Momo Point"]:
    print(f"    {line}")

print("\n== query-based CDC: SELECT * FROM restaurants WHERE updated_at > last_watermark ==")
for row in db.poll_changed_since(watermark):
    print(f"    {row}")
print("    Sees only the CURRENT state of changed rows: restaurant 1 once (4.5), restaurant 4.")
print("    Misses: the delete of 3 (the row is gone), the intermediate 4.3 and 2.0, and any change that doesn't touch")
print("    updated_at. It also loads the source DB with repeated queries.")

print("\n== log-based CDC: read the database's change log after LSN 3 ==")
for e in db.debezium_events(after_lsn=last_lsn):
    v = e["value"]
    print(f"    lsn {v['source']['lsn']:2d} op={v['op']} before={v['before'] and v['before']['rating']} after={v['after'] and (v['after']['name'], v['after']['rating'])}")
print("    Every change in commit order, deletes included, with before and after images, without querying the table.")
print("    That's what Debezium reads from Postgres' WAL / MySQL's binlog (here: SQLite triggers stand in for the WAL).")

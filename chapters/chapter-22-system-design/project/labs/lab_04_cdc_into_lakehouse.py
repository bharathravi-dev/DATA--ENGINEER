"""Lab 04: CDC from an OLTP database into a lakehouse table. A change log (like Debezium's) arrives with duplicates
and out of order across partitions; the apply step must use the log position (LSN), handle deletes, and be
idempotent. Verified against the source's final state. Plus an SCD2 history table from the same log."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402
import pandas as pd  # noqa: E402

from common import CITIES, title  # noqa: E402

rnd = random.Random(4)
title("1. the source: FoodRun's restaurants table in Postgres, with 5,000 changes")
source, log, lsn = {}, [], 0
for i in range(1, 501):
    lsn += 1
    source[i] = {"id": i, "name": f"Restaurant {i}", "city": rnd.choice(CITIES), "commission": 18.0}
    log.append({"lsn": lsn, "op": "c", "id": i, **{k: v for k, v in source[i].items() if k != "id"}})
for _ in range(4_500):
    lsn += 1
    i = rnd.choice(list(source))
    if rnd.random() < 0.03:
        log.append({"lsn": lsn, "op": "d", "id": i, "name": None, "city": None, "commission": None})
        del source[i]
    else:
        source[i] = {**source[i], "city": rnd.choice(CITIES), "commission": rnd.choice([12.0, 15.0, 18.0, 20.0])}
        log.append({"lsn": lsn, "op": "u", "id": i, **{k: v for k, v in source[i].items() if k != "id"}})
print(f"  {len(log):,} change events; source now has {len(source)} rows ({500 - len(source)} deleted)")

title("2. what arrives: at-least-once delivery, partitioned by key, consumed in batches")
arrived = log + rnd.sample(log, 300)                       # 300 redelivered events (consumer restarts)
rnd.shuffle(arrived)                                        # worst case: keyed partitions keep per-key order, but redeliveries and re-partitioning break it
batches = [arrived[i:i + 1_000] for i in range(0, len(arrived), 1_000)]
print(f"  {len(arrived):,} events incl. 300 duplicates, shuffled, in {len(batches)} micro-batches")

con = duckdb.connect()
con.execute("CREATE TABLE restaurants (id INT PRIMARY KEY, name TEXT, city TEXT, commission DOUBLE, _lsn BIGINT, _deleted BOOLEAN)")


def apply_naive(batch):
    for e in batch:                                        # last-arrived wins: wrong when events are out of order
        if e["op"] == "d":
            con.execute("DELETE FROM naive WHERE id = ?", [e["id"]])
        else:
            con.execute("INSERT OR REPLACE INTO naive VALUES (?, ?, ?, ?)", [e["id"], e["name"], e["city"], e["commission"]])


def apply_merge(batch):
    """Keep the latest change per key within the batch, then MERGE only if it is newer than what the table has.
    Deletes become tombstones (_deleted = true) so a late, older update can't resurrect the row."""
    df = pd.DataFrame(batch)
    latest = df.sort_values("lsn").drop_duplicates("id", keep="last")
    con.register("b", latest)
    con.execute("""
        MERGE INTO restaurants t USING b ON t.id = b.id
        WHEN MATCHED AND b.lsn > t._lsn THEN UPDATE SET name = b.name, city = b.city, commission = b.commission,
                                                        _lsn = b.lsn, _deleted = (b.op = 'd')
        WHEN NOT MATCHED THEN INSERT VALUES (b.id, b.name, b.city, b.commission, b.lsn, b.op = 'd')""")
    con.unregister("b")


def compare(sql):
    got = {r[0]: r[1:] for r in con.execute(sql).fetchall()}
    want = {i: (r["name"], r["city"], r["commission"]) for i, r in source.items()}
    return sum(1 for i in set(got) | set(want) if got.get(i) != want.get(i))


title("3. naive apply (last arrival wins) vs MERGE by LSN")
con.execute("CREATE TABLE naive (id INT PRIMARY KEY, name TEXT, city TEXT, commission DOUBLE)")
for b in batches:
    apply_naive(b)
print(f"  naive: {compare('SELECT id, name, city, commission FROM naive ORDER BY id')} rows differ from the source")
for b in batches:
    apply_merge(b)
diff = compare("SELECT id, name, city, commission FROM restaurants WHERE NOT _deleted")
print(f"  MERGE by LSN with tombstones: {diff} rows differ from the source")
assert diff == 0

title("4. idempotency: replay every batch again (a consumer restarted from an old offset)")
for b in batches:
    apply_merge(b)
diff2 = compare("SELECT id, name, city, commission FROM restaurants WHERE NOT _deleted")
print(f"  after a full replay: {diff2} rows differ; table version unchanged for already-applied events")
assert diff2 == 0
print("  Tombstones are purged later (e.g. after 7 days) once no older event can still arrive.")

title("5. SCD2 history from the same log (who had which commission when)")
hist = pd.DataFrame(sorted({e["lsn"]: e for e in arrived}.values(), key=lambda e: e["lsn"]))   # dedupe on LSN, order
hist["valid_to_lsn"] = hist.groupby("id").lsn.shift(-1)
con.register("h", hist)
n = con.execute("SELECT count(*) FROM h WHERE op <> 'd'").fetchone()[0]
r42 = con.execute("""SELECT lsn, valid_to_lsn, city, commission FROM h WHERE id = 42 AND op <> 'd' ORDER BY lsn LIMIT 4""").fetchall()
print(f"  {n:,} versions; restaurant 42's first versions (valid from LSN, valid to LSN): {r42}")
print("  In production: Debezium -> Kafka -> Spark/DLT; the LSN (or the source commit timestamp + LSN) is the ordering key;")
print("  Databricks APPLY CHANGES / AUTO CDC does steps 3-5 with SEQUENCE BY (Ch 14).")

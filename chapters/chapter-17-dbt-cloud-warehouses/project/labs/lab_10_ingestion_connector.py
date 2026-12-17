"""Lab 10: what an ingestion tool (Fivetran, Airbyte, AWS Glue / AppFlow, Azure Data Factory copy activity) does
under the hood, built small: copy a source table into the warehouse's raw schema, incrementally, using a cursor
column and a saved state, and where that approach breaks.

Source: FoodRun's app database (SQLite). Destination: raw_sync.orders in the DuckDB warehouse.
Sync modes shown: incremental dedup (cursor + upsert on primary key) and full refresh. The third common mode,
incremental append, inserts changed rows without dedup, so the raw table keeps every version (dedup later in dbt).
"""
import json
import sqlite3
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import HERE  # noqa: E402

WORK = HERE / "work" / "connector"
WORK.mkdir(parents=True, exist_ok=True)
SRC, DST, STATE = WORK / "app.sqlite", WORK / "warehouse.duckdb", WORK / "state.json"
for p in (SRC, DST, STATE):
    p.unlink(missing_ok=True)

src = sqlite3.connect(SRC)
src.execute("create table orders (id integer primary key, status text, amount int, updated_at text)")
src.executemany("insert into orders values (?,?,?,?)", [(i, "placed", 100 * i, f"2026-03-01 10:{i:02d}:00") for i in range(1, 6)])
src.commit()
dst = duckdb.connect(str(DST))
dst.execute("create schema raw_sync")
dst.execute("create table raw_sync.orders (id int primary key, status varchar, amount int, updated_at varchar, _synced_at timestamp)")


def sync(mode):
    """mode: full | dedup. Returns rows read from the source."""
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    cursor = state.get("orders", {}).get("cursor", "")
    if mode == "full":
        rows = src.execute("select * from orders").fetchall()
        dst.execute("delete from raw_sync.orders")
    else:
        rows = src.execute("select * from orders where updated_at > ? order by updated_at", [cursor]).fetchall()
    for r in rows:   # upsert on the primary key (a full refresh emptied the table first)
        dst.execute("insert or replace into raw_sync.orders values (?,?,?,?, now())", list(r))
    if rows:
        state["orders"] = {"cursor": max(r[3] for r in rows)}
        STATE.write_text(json.dumps(state))   # checkpoint only AFTER the load succeeded
    return len(rows)


def show(label):
    print(f"    {label:52s} warehouse: {dst.execute('select id, status from raw_sync.orders order by id').fetchall()}")


print("== first sync (incremental dedup, empty state = everything) ==")
print("    rows read:", sync("dedup")); show("after sync 1"); print("    state:", STATE.read_text())

print("\n== source changes: order 2 delivered, order 6 created ==")
src.execute("update orders set status='delivered', updated_at='2026-03-01 11:00:00' where id=2")
src.execute("insert into orders values (6, 'placed', 600, '2026-03-01 11:05:00')")
src.commit()
print("    rows read:", sync("dedup"), "(only the 2 changed rows, thanks to the cursor)"); show("after sync 2")

print("\n== blind spot 1: a HARD DELETE in the source ==")
src.execute("delete from orders where id=3"); src.commit()
print("    rows read:", sync("dedup")); show("order 3 still in the warehouse")
print("    -> cursor-based sync cannot see deletes. Fixes: soft deletes (deleted_at column) in the app, periodic")
print("       full refresh, or log-based CDC (Fivetran/Airbyte read the WAL/binlog, as in Chapter 14).")

print("\n== blind spot 2: an update that does NOT bump updated_at (a bug or a manual SQL fix in the app DB) ==")
src.execute("update orders set amount = 9999 where id=4"); src.commit()
print("    rows read:", sync("dedup")); print("    warehouse amount for order 4:", dst.execute("select amount from raw_sync.orders where id=4").fetchone()[0],
                                                "| source:", src.execute("select amount from orders where id=4").fetchone()[0])

print("\n== blind spot 3: a transaction that commits late with an OLDER updated_at than the saved cursor ==")
src.execute("insert into orders values (7, 'placed', 700, '2026-03-01 10:59:00')"); src.commit()
print("    rows read:", sync("dedup"), "-> order 7 is missed forever")
print("    -> fix: re-read a lookback window (updated_at > cursor - 10 minutes) and dedup on the primary key")

print("\n== a full refresh repairs all three, at the cost of re-reading everything ==")
print("    rows read:", sync("full")); show("after full refresh")
print("    order 4 amount now:", dst.execute("select amount from raw_sync.orders where id=4").fetchone()[0])
print("""
Choosing a tool (details in lesson 10):
  * Fivetran: managed SaaS, hundreds of connectors, priced on monthly active rows (⚠️ VERIFY pricing model)
  * Airbyte: open source (self-host) or cloud, write your own connectors with the CDK
  * AWS Glue / DMS, Azure Data Factory, GCP Datastream: cloud-native, cheap inside their own cloud
  * Custom code (like this lab): only when no connector exists or volume makes per-row pricing too expensive""")

"""Lab 05: incremental loads from SQL Server into a Lakehouse table (the Copy-activity pattern).

Source: SQL Server 2022 (the FoodRun orders database). Target: a Delta table (delta-rs).
1. Watermark pattern: copy rows with modified_at > last watermark, store the new watermark
   in a control table. Rerun-safe because the target is MERGEd on order_id.
2. The gap: a deleted source row never shows up in "modified_at > watermark".
3. Change Tracking (built into SQL Server / Azure SQL): CHANGETABLE(CHANGES ...) returns
   inserts, updates AND deletes since a version, so the target matches the source exactly.
Fabric pipelines do (1) with a Lookup + Copy + Stored procedure; Fabric Mirroring does (3) for you.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pyarrow as pa  # noqa: E402
from deltalake import DeltaTable, QueryBuilder, write_deltalake  # noqa: E402

from common import LAKE, make_orders, sql_conn  # noqa: E402

DB = "foodrun_oltp"
TARGET = LAKE / "Tables" / "bronze_orders_inc"
SCHEMA = pa.schema([("order_id", pa.int64()), ("city", pa.string()), ("status", pa.string()),
                    ("amount", pa.float64()), ("modified_at", pa.string())])


def setup():
    with sql_conn() as c:
        cur = c.cursor()
        cur.execute(f"IF DB_ID('{DB}') IS NOT NULL BEGIN ALTER DATABASE {DB} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                    f"DROP DATABASE {DB}; END")
        cur.execute(f"CREATE DATABASE {DB}")
        cur.execute(f"ALTER DATABASE {DB} SET CHANGE_TRACKING = ON (CHANGE_RETENTION = 2 DAYS, AUTO_CLEANUP = ON)")
    with sql_conn(DB) as c:
        cur = c.cursor()
        cur.execute("""CREATE TABLE dbo.orders (
            order_id BIGINT PRIMARY KEY, customer_id INT, city NVARCHAR(30), status NVARCHAR(20),
            amount DECIMAL(12,2), placed_at DATETIME2, modified_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME())""")
        cur.execute("ALTER TABLE dbo.orders ENABLE CHANGE_TRACKING")
        cur.execute("CREATE SCHEMA etl")
        cur.execute("CREATE TABLE etl.watermarks (table_name SYSNAME PRIMARY KEY, last_modified DATETIME2, last_ct_version BIGINT)")
        cur.execute("INSERT etl.watermarks VALUES ('dbo.orders', '1900-01-01', 0)")


def insert(orders, modified: str):
    with sql_conn(DB) as c:
        c.cursor().executemany(
            "INSERT dbo.orders (order_id, customer_id, city, status, amount, placed_at, modified_at) VALUES (%d,%d,%s,%s,%s,%s,%s)",
            [(o["order_id"], o["customer_id"], o["city"], o["status"], o["amount"], o["placed_at"][:19], modified) for o in orders])


def merge(rows: list[tuple], deletes: list[int] | None = None) -> dict:
    data = pa.Table.from_pylist([dict(zip(SCHEMA.names, r, strict=True)) for r in rows], schema=SCHEMA)
    if not TARGET.exists():
        write_deltalake(str(TARGET), data)
        return {"inserted": len(rows), "updated": 0, "deleted": 0}
    dt = DeltaTable(str(TARGET))
    m = (dt.merge(data, "t.order_id = s.order_id", source_alias="s", target_alias="t")
           .when_matched_update_all().when_not_matched_insert_all().execute())
    out = {"inserted": m["num_target_rows_inserted"], "updated": m["num_target_rows_updated"], "deleted": 0}
    if deletes:
        out["deleted"] = DeltaTable(str(TARGET)).delete(f"order_id IN ({','.join(map(str, deletes))})")["num_deleted_rows"]
    return out


def watermark_run() -> dict:
    with sql_conn(DB) as c:
        cur = c.cursor()
        cur.execute("SELECT last_modified FROM etl.watermarks WHERE table_name = 'dbo.orders'")
        wm = cur.fetchone()[0]
        cur.execute("SELECT MAX(modified_at) FROM dbo.orders")       # new watermark, read BEFORE copying
        new_wm = cur.fetchone()[0]
        cur.execute("SELECT order_id, city, status, CAST(amount AS FLOAT), CONVERT(VARCHAR(27), modified_at, 126) "
                    "FROM dbo.orders WHERE modified_at > %s AND modified_at <= %s", (wm, new_wm))
        rows = cur.fetchall()
        stats = merge(rows)
        cur.execute("UPDATE etl.watermarks SET last_modified = %s WHERE table_name = 'dbo.orders'", (new_wm,))
    return {"copied": len(rows), **stats}


def ct_run() -> dict:
    with sql_conn(DB) as c:
        cur = c.cursor()
        cur.execute("SELECT last_ct_version FROM etl.watermarks WHERE table_name = 'dbo.orders'")
        last = cur.fetchone()[0]
        cur.execute("SELECT CHANGE_TRACKING_CURRENT_VERSION()")
        now = cur.fetchone()[0]
        cur.execute("""SELECT ct.SYS_CHANGE_OPERATION, ct.order_id, o.city, o.status, CAST(o.amount AS FLOAT),
                              CONVERT(VARCHAR(27), o.modified_at, 126)
                       FROM CHANGETABLE(CHANGES dbo.orders, %d) AS ct
                       LEFT JOIN dbo.orders o ON o.order_id = ct.order_id""", (last,))
        changes = cur.fetchall()
        upserts = [r[1:] for r in changes if r[0] in ("I", "U")]
        deletes = [r[1] for r in changes if r[0] == "D"]
        stats = merge(upserts, deletes)
        cur.execute("UPDATE etl.watermarks SET last_ct_version = %d WHERE table_name = 'dbo.orders'", (now,))
    return {"changes": len(changes), **stats}


def compare() -> tuple[int, int, bool]:
    with sql_conn(DB) as c:
        cur = c.cursor()
        cur.execute("SELECT order_id, status FROM dbo.orders")
        src = dict(cur.fetchall())
    rows = QueryBuilder().register("t", DeltaTable(str(TARGET))).execute("SELECT order_id, status FROM t").read_all()
    tgt = {r["order_id"]: r["status"] for r in pa.table(rows).to_pylist()}
    return len(src), len(tgt), src == tgt


def main() -> dict:
    shutil.rmtree(TARGET, ignore_errors=True)
    setup()
    orders = make_orders(days=2)
    day1 = [o for o in orders if o["placed_at"] < "2026-12-01T18:30"]
    day2 = [o for o in orders if o not in day1]
    insert(day1, "2026-12-02 01:00:00")
    print("1) watermark pattern")
    r1 = watermark_run()
    print(f"   run 1 (first load): copied {r1['copied']}, inserted {r1['inserted']}")
    r_again = watermark_run()
    print(f"   rerun with no changes: copied {r_again['copied']}")

    refund = [o["order_id"] for o in day1 if o["status"] == "delivered"][:5]
    test_orders = [day1[-1]["order_id"], day1[-2]["order_id"]]
    with sql_conn(DB) as c:
        cur = c.cursor()
        cur.execute(f"UPDATE dbo.orders SET status = 'refunded', modified_at = '2026-12-02 10:00:00' "
                    f"WHERE order_id IN ({','.join(map(str, refund))})")
        cur.execute(f"DELETE dbo.orders WHERE order_id IN ({','.join(map(str, test_orders))})")
    insert(day2, "2026-12-03 01:00:00")
    print(f"   source changes: {len(day2)} new orders, 5 refunds, 2 test orders deleted")
    r2 = watermark_run()
    n_src, n_tgt, same = compare()
    print(f"   run 2: copied {r2['copied']} (inserted {r2['inserted']}, updated {r2['updated']})")
    print(f"2) source has {n_src} rows, target has {n_tgt}: equal = {same}  <- the 2 deletes never arrived")

    print("3) change tracking: rebuild the target from version 0, then apply changes incrementally")
    shutil.rmtree(TARGET, ignore_errors=True)
    with sql_conn(DB) as c:
        c.cursor().execute("UPDATE etl.watermarks SET last_ct_version = 0")
    r3 = ct_run()
    n_src, n_tgt, same_ct = compare()
    print(f"   CHANGETABLE since version 0: {r3['changes']} changed keys -> target {n_tgt} rows, source {n_src}: equal = {same_ct}")
    with sql_conn(DB) as c:
        c.cursor().execute(f"DELETE dbo.orders WHERE order_id = {day2[0]['order_id']}; "
                           f"UPDATE dbo.orders SET status = 'refunded' WHERE order_id = {day2[1]['order_id']}")
    r4 = ct_run()
    n_src, n_tgt, same_ct2 = compare()
    print(f"   one more delete + one update: {r4['changes']} changes (updated {r4['updated']}, deleted {r4['deleted']}); "
          f"equal = {same_ct2}")
    return {"r1": r1, "rerun": r_again["copied"], "r2": r2, "watermark_equal": same, "ct_equal": same_ct and same_ct2,
            "r4": r4}


if __name__ == "__main__":
    main()

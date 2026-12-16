"""Mini project: FoodRun on Microsoft Fabric patterns, end to end on local stand-ins.

  SQL Server (orders OLTP) ──Change Tracking──► Lakehouse bronze (Delta) ──MERGE──► silver ──► gold_daily_city
                                                                                               │ load
                                                                                               ▼
                                                       Warehouse (T-SQL) dw.gold_daily_city + row-level security
  App ──► Event Hubs "app-events" ──► consumer ──► Eventhouse (KQL) AppEvents ──► real-time funnel

Day 1 and day 2: new orders, refunds of day-1 orders, a deleted test order, a rerun of the
pipeline with no changes. Checks: gold = source; warehouse = gold; KQL order events = orders sent.
In Fabric: a pipeline (Copy with CT or Mirroring) + notebooks (Spark) + a Warehouse + an Eventstream.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb  # noqa: E402
import pyarrow as pa  # noqa: E402
from azure.eventhub import EventData  # noqa: E402
from azure.eventhub.aio import EventHubConsumerClient, EventHubProducerClient  # noqa: E402
from deltalake import DeltaTable, QueryBuilder, write_deltalake  # noqa: E402

from common import EVENTHUBS, LAKE, ist_date, kusto, make_orders, sql_conn  # noqa: E402

OLTP, DW = "foodrun_app", "foodrun_wh"
T = LAKE / "Tables"
RUN = uuid.uuid4().hex[:8]
SILVER_SCHEMA = pa.schema([("order_id", pa.int64()), ("city", pa.string()), ("status", pa.string()),
                           ("amount", pa.float64()), ("order_date", pa.string()), ("_op", pa.string())])


# ---------- source ----------
def reset_source():
    with sql_conn() as c:
        cur = c.cursor()
        for db in (OLTP, DW):
            cur.execute(f"IF DB_ID('{db}') IS NOT NULL BEGIN ALTER DATABASE {db} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                        f"DROP DATABASE {db}; END")
            cur.execute(f"CREATE DATABASE {db}")
        cur.execute(f"ALTER DATABASE {OLTP} SET CHANGE_TRACKING = ON (CHANGE_RETENTION = 3 DAYS, AUTO_CLEANUP = ON)")
    with sql_conn(OLTP) as c:
        cur = c.cursor()
        cur.execute("""CREATE TABLE dbo.orders (order_id BIGINT PRIMARY KEY, city NVARCHAR(30), status NVARCHAR(20),
                       amount DECIMAL(12,2), placed_at DATETIME2)""")
        cur.execute("ALTER TABLE dbo.orders ENABLE CHANGE_TRACKING")
        cur.execute("CREATE TABLE dbo.etl_state (k SYSNAME PRIMARY KEY, v BIGINT)")
        cur.execute("INSERT dbo.etl_state VALUES ('ct_version', -1)")


def app_writes(orders, refunds=(), deletes=()):
    with sql_conn(OLTP) as c:
        cur = c.cursor()
        cur.executemany("INSERT dbo.orders VALUES (%d, %s, %s, %s, %s)",
                        [(o["order_id"], o["city"], o["status"], o["amount"], o["placed_at"][:19]) for o in orders])
        for oid in refunds:
            cur.execute("UPDATE dbo.orders SET status = 'refunded' WHERE order_id = %d", (oid,))
        for oid in deletes:
            cur.execute("DELETE dbo.orders WHERE order_id = %d", (oid,))


# ---------- lakehouse ----------
def extract_to_bronze() -> dict:
    """Copy activity with Change Tracking: first run = full copy, later runs = changes only."""
    with sql_conn(OLTP) as c:
        cur = c.cursor()
        cur.execute("SELECT v FROM dbo.etl_state WHERE k = 'ct_version'")
        last = cur.fetchone()[0]
        cur.execute("SELECT CHANGE_TRACKING_CURRENT_VERSION()")
        now = cur.fetchone()[0]
        cols = "o.order_id, o.city, o.status, CAST(o.amount AS FLOAT), CONVERT(VARCHAR(19), o.placed_at, 126)"
        if last < 0:
            cur.execute(f"SELECT 'I', {cols} FROM dbo.orders o")
        else:
            cur.execute(f"""SELECT ct.SYS_CHANGE_OPERATION, ct.order_id, o.city, o.status, CAST(o.amount AS FLOAT),
                                   CONVERT(VARCHAR(19), o.placed_at, 126)
                            FROM CHANGETABLE(CHANGES dbo.orders, {last}) ct LEFT JOIN dbo.orders o ON o.order_id = ct.order_id""")
        rows = cur.fetchall()
        if rows:
            batch = pa.Table.from_pylist([{"order_id": r[1], "city": r[2], "status": r[3], "amount": r[4],
                                           "order_date": ist_date(r[5] + "+00:00") if r[5] else None, "_op": r[0]}
                                          for r in rows], schema=SILVER_SCHEMA)
            batch = batch.append_column("_batch", pa.array([now] * len(rows), pa.int64()))
            write_deltalake(str(T / "bronze_order_changes"), batch, mode="append")
        cur.execute("UPDATE dbo.etl_state SET v = %d WHERE k = 'ct_version'", (now,))
    return {"changes": len(rows), "ops": {op: sum(r[0] == op for r in rows) for op in "IUD"}, "version": now}


def bronze_to_silver(since_batch: int) -> dict:
    path = T / "bronze_order_changes"
    if not path.exists():
        return {"upserts": 0, "deletes": 0}
    qb = QueryBuilder().register("b", DeltaTable(str(path)))
    cols = "order_id, city, status, amount, order_date"
    target = pa.schema([f for f in SILVER_SCHEMA if f.name != "_op"])
    ups = pa.table(qb.execute(f"SELECT {cols} FROM b WHERE _batch > {since_batch} AND _op <> 'D'").read_all()).cast(target)
    dels = pa.table(qb.execute(f"SELECT order_id FROM b WHERE _batch > {since_batch} AND _op = 'D'").read_all())["order_id"].to_pylist()
    if ups.num_rows == 0 and not dels:
        return {"upserts": 0, "deletes": 0}
    silver = T / "silver_orders"
    if ups.num_rows == 0:
        m = {"num_target_rows_inserted": 0, "num_target_rows_updated": 0}
    elif not silver.exists():
        write_deltalake(str(silver), ups)
        m = {"num_target_rows_inserted": ups.num_rows, "num_target_rows_updated": 0}
    else:
        m = (DeltaTable(str(silver)).merge(ups, "t.order_id = s.order_id", source_alias="s", target_alias="t")
             .when_matched_update_all().when_not_matched_insert_all().execute())
    nd = DeltaTable(str(silver)).delete(f"order_id IN ({','.join(map(str, dels))})")["num_deleted_rows"] if dels else 0
    return {"inserted": m["num_target_rows_inserted"], "updated": m["num_target_rows_updated"], "deleted": nd}


def silver_to_gold() -> pa.Table:
    con = duckdb.connect()
    con.register("silver", pa.table(QueryBuilder().register("s", DeltaTable(str(T / "silver_orders")))
                                     .execute("SELECT * FROM s").read_all()))
    gold = con.sql("""SELECT order_date, city, COUNT(*) AS orders,
                                 SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END) AS delivered,
                                 ROUND(SUM(CASE WHEN status = 'delivered' THEN amount ELSE 0 END), 2) AS net_revenue
                          FROM silver GROUP BY 1, 2 ORDER BY 1, 2""").to_arrow_table()
    write_deltalake(str(T / "gold_daily_city"), gold, mode="overwrite")
    return gold


# ---------- warehouse ----------
def load_warehouse(gold: pa.Table):
    with sql_conn(DW) as c:
        cur = c.cursor()
        cur.execute("""IF OBJECT_ID('dbo.gold_daily_city') IS NULL
                       CREATE TABLE dbo.gold_daily_city (order_date DATE, city NVARCHAR(30), orders INT, delivered INT,
                                                         net_revenue DECIMAL(14,2))""")
        cur.execute("TRUNCATE TABLE dbo.gold_daily_city")       # full refresh of a small gold table: rerun-safe
        cur.executemany("INSERT dbo.gold_daily_city VALUES (%s, %s, %d, %d, %s)",
                        [(r["order_date"], r["city"], r["orders"], r["delivered"], r["net_revenue"]) for r in gold.to_pylist()])
        cur.execute("""IF USER_ID('west_manager') IS NULL BEGIN
                         EXEC('CREATE USER west_manager WITHOUT LOGIN');
                         EXEC('GRANT SELECT ON dbo.gold_daily_city TO west_manager');
                         EXEC('CREATE FUNCTION dbo.fn_west(@city NVARCHAR(30)) RETURNS TABLE WITH SCHEMABINDING AS
                               RETURN SELECT 1 AS ok WHERE @city = ''Pune'' OR USER_NAME() = ''dbo''');
                         EXEC('CREATE SECURITY POLICY dbo.west_only ADD FILTER PREDICATE dbo.fn_west(city)
                               ON dbo.gold_daily_city WITH (STATE = ON)');
                       END""")


def warehouse_totals(user: str | None = None) -> tuple:
    with sql_conn(DW) as c:
        cur = c.cursor()
        if user:
            cur.execute(f"EXECUTE AS USER = '{user}'")
        cur.execute("SELECT COUNT(DISTINCT city), SUM(orders), CAST(SUM(net_revenue) AS FLOAT) FROM dbo.gold_daily_city")
        r = cur.fetchone()
        if user:
            cur.execute("REVERT")
        return r


# ---------- real time ----------
async def stream_events(orders) -> int:
    prod = EventHubProducerClient.from_connection_string(EVENTHUBS, eventhub_name="app-events")
    async with prod:
        batch = await prod.create_batch()
        n = 0
        for o in orders:
            for name in ("checkout", "order_placed"):
                ev = EventData(json.dumps({"ts": o["placed_at"], "event": name, "order_id": o["order_id"], "city": o["city"]}))
                ev.properties = {"run": RUN}
                try:
                    batch.add(ev)
                except ValueError:
                    await prod.send_batch(batch)
                    batch = await prod.create_batch()
                    batch.add(ev)
                n += 1
        await prod.send_batch(batch)
    return n


POSITIONS: dict[str, int] = {}      # last sequence number read per partition (a checkpoint, kept in memory here)


async def events_to_kql(seconds: float = 8) -> int:
    """The Eventstream: read new events since the last checkpoint and ingest them into the Eventhouse table."""
    got = []
    client = EventHubConsumerClient.from_connection_string(EVENTHUBS, consumer_group="kql", eventhub_name="app-events")

    async def on_event(pc, ev):
        if ev is None:
            return
        POSITIONS[pc.partition_id] = ev.sequence_number
        if (ev.properties or {}).get(b"run", b"").decode() == RUN:
            got.append(ev.body_as_str())

    async with client:
        start = dict(POSITIONS) or "-1"
        task = asyncio.create_task(client.receive(on_event=on_event, starting_position=start,
                                                  starting_position_inclusive=False, max_wait_time=2))
        await asyncio.sleep(seconds)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    if got:
        k = kusto()
        mapping = '[{"column":"Raw","Properties":{"Path":"$"}}]'
        for i in range(0, len(got), 2000):
            k.execute_mgmt("NetDefaultDB", f".ingest inline into table FoodRunEvents with (format='multijson', "
                                           f"ingestionMapping='{mapping}') <|\n" + "\n".join(got[i:i + 2000]))
    return len(got)


def kql_orders() -> list:
    return [list(r) for r in kusto().execute("NetDefaultDB", """FoodRunEvents
        | where tostring(Raw.event) == 'order_placed'
        | summarize orders = count(), distinct_orders = count_distinct(tolong(Raw.order_id)) by city = tostring(Raw.city)
        | order by city asc""").primary_results[0]]


def main() -> dict:
    shutil.rmtree(LAKE, ignore_errors=True)
    reset_source()
    k = kusto()
    k.execute_mgmt("NetDefaultDB", ".drop table FoodRunEvents ifexists")
    k.execute_mgmt("NetDefaultDB", ".create table FoodRunEvents (Raw: dynamic)")
    orders = make_orders(days=2, seed=341, start_id=8000)
    day1 = [o for o in orders if ist_date(o["placed_at"]) == "2026-12-01"]
    day2 = [o for o in orders if ist_date(o["placed_at"]) == "2026-12-02"]
    res, batch = {}, -1

    def pipeline(label):
        nonlocal batch
        ex = extract_to_bronze()
        sv = bronze_to_silver(batch)
        batch = ex["version"]
        gold = silver_to_gold()
        load_warehouse(gold)
        print(f"   pipeline {label}: CT changes {ex['changes']} {ex['ops']} -> silver {sv} -> gold {gold.num_rows} rows")
        return gold

    def check(label, expected_orders):
        with sql_conn(OLTP) as c:
            cur = c.cursor()
            cur.execute("SELECT COUNT(*), CAST(SUM(CASE WHEN status = 'delivered' THEN amount ELSE 0 END) AS FLOAT) FROM dbo.orders")
            src = cur.fetchone()
        gold = pa.table(QueryBuilder().register("g", DeltaTable(str(T / "gold_daily_city")))
                        .execute("SELECT SUM(orders) AS n, SUM(net_revenue) AS r FROM g").read_all()).to_pylist()[0]
        wh = warehouse_totals()
        ok = src[0] == gold["n"] == wh[1] == expected_orders and abs(src[1] - gold["r"]) < 0.01 and abs(src[1] - wh[2]) < 0.01
        print(f"   check {label}: source {src[0]} orders ₹{src[1]:,.2f} | gold {gold['n']} ₹{gold['r']:,.2f} | "
              f"warehouse {wh[1]} ₹{wh[2]:,.2f} -> {ok}")
        return ok

    print("== Day 1")
    app_writes(day1)
    pipeline("run 1 (full)")
    res["day1"] = check("day 1", len(day1))
    pipeline("rerun, no changes")
    res["rerun"] = check("after rerun", len(day1))
    sent = asyncio.run(stream_events(day1))
    got = asyncio.run(events_to_kql())
    print(f"   real time: sent {sent} events to Event Hubs, ingested {got} into the Eventhouse")

    print("\n== Day 2")
    refunds = [o["order_id"] for o in day1 if o["status"] == "delivered"][:5]
    test_order = day1[-1]["order_id"]
    app_writes(day2, refunds=refunds, deletes=[test_order])
    print(f"   app: {len(day2)} new orders, 5 refunds of day-1 orders, 1 test order deleted")
    pipeline("run 2 (incremental)")
    res["day2"] = check("day 2", len(day1) + len(day2) - 1)
    sent2 = asyncio.run(stream_events(day2))
    got2 = asyncio.run(events_to_kql())
    kq = kql_orders()
    total, distinct = sum(r[1] for r in kq), sum(r[2] for r in kq)
    res["kql"] = total == distinct == len(day1) + len(day2)
    print(f"   real time: +{sent2} events, ingested {got2} (resumed from the checkpoint, no re-reads)")
    print(f"   KQL order_placed by city: {', '.join(f'{r[0]} {r[1]}' for r in kq)}; total {total}, distinct {distinct}, "
          f"orders placed {len(day1) + len(day2)}: {res['kql']}")

    west = warehouse_totals("west_manager")
    res["rls"] = west[0] == 1
    print(f"\n   warehouse as west_manager (RLS): {west[0]} city, {west[1]} orders, ₹{west[2]:,.2f}")
    print(f"\nall checks pass: {all(res.values())}")
    return res


if __name__ == "__main__":
    main()

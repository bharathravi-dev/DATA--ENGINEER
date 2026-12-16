"""Lab 07: change data capture from Postgres into a streaming lakehouse table (Apache Paimon).

1. Postgres has a FoodRun orders table (logical replication on). Flink CDC reads a consistent snapshot,
   then follows the write-ahead log, with no Kafka or Debezium server in between
2. The stream is written into a Paimon primary-key table: inserts, updates and deletes are merged by key,
   committed on every Flink checkpoint
3. While the job runs, the app inserts, refunds and deletes orders; a batch query on Paimon then equals Postgres
4. Paimon's system tables show the snapshots (one per checkpoint) and the table's changelog
Needs infra/up.sh (Postgres) and the jars from infra/jars.sh.
"""
from __future__ import annotations

import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psycopg  # noqa: E402

from common import CITIES, DATA, PG, rows, table_env  # noqa: E402

WAREHOUSE = DATA / "paimon"


def pg():
    return psycopg.connect(**PG, autocommit=True)


def reset_source(n=200, seed=7):
    rnd = random.Random(seed)
    with pg() as c:
        c.execute("SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = 'flink_lab07'")
        c.execute("DROP TABLE IF EXISTS orders")
        c.execute("""CREATE TABLE orders (order_id BIGINT PRIMARY KEY, city TEXT NOT NULL, status TEXT NOT NULL,
                     amount NUMERIC(10,2) NOT NULL, updated_at TIMESTAMP NOT NULL DEFAULT now())""")
        # Without this, UPDATE/DELETE events carry no "before" image and the Flink CDC source fails with
        # 'The "before" field of UPDATE/DELETE message is null' (alternative: 'changelog-mode' = 'upsert').
        c.execute("ALTER TABLE orders REPLICA IDENTITY FULL")
        with c.cursor() as cur:
            cur.executemany("INSERT INTO orders (order_id, city, status, amount) VALUES (%s, %s, 'delivered', %s)",
                            [(90000 + i, rnd.choice(CITIES), rnd.choice([199, 249, 349, 499, 649])) for i in range(n)])


def app_changes(seed=8):
    rnd = random.Random(seed)
    with pg() as c, c.cursor() as cur:
        cur.executemany("INSERT INTO orders (order_id, city, status, amount) VALUES (%s, %s, 'placed', %s)",
                        [(90200 + i, rnd.choice(CITIES), rnd.choice([199, 249, 349])) for i in range(30)])
        cur.execute("UPDATE orders SET status = 'refunded', updated_at = now() WHERE order_id IN (90003, 90010, 90042, 90077, 90150)")
        cur.execute("UPDATE orders SET status = 'delivered', updated_at = now() WHERE order_id BETWEEN 90200 AND 90209")
        cur.execute("DELETE FROM orders WHERE order_id IN (90198, 90199)")
    return {"inserted": 30, "refunded": 5, "delivered_now": 10, "deleted": 2}


def pg_summary():
    with pg() as c:
        return c.execute("SELECT COUNT(*), SUM(amount)::float, COUNT(*) FILTER (WHERE status = 'refunded'), "
                         "COUNT(*) FILTER (WHERE status = 'placed') FROM orders").fetchone()


def paimon_ddl(t):
    t.execute_sql(f"CREATE CATALOG lake WITH ('type' = 'paimon', 'warehouse' = 'file://{WAREHOUSE}')")
    t.execute_sql("CREATE DATABASE IF NOT EXISTS lake.foodrun")


def main(quiet: bool = False) -> dict:
    log = (lambda *a: None) if quiet else print
    shutil.rmtree(WAREHOUSE, ignore_errors=True)
    reset_source()
    t = table_env(parallelism=1, jars=("postgres-cdc", "paimon", "hadoop"))
    t.get_config().set("execution.checkpointing.interval", "2s")
    paimon_ddl(t)
    t.execute_sql("""CREATE TABLE IF NOT EXISTS lake.foodrun.orders (
        order_id BIGINT, city STRING, status STRING, amount DECIMAL(10,2), updated_at TIMESTAMP(3),
        PRIMARY KEY (order_id) NOT ENFORCED
    ) WITH ('bucket' = '2', 'changelog-producer' = 'input')""")
    t.execute_sql(f"""CREATE TEMPORARY TABLE pg_orders (
        order_id BIGINT, city STRING, status STRING, amount DECIMAL(10,2), updated_at TIMESTAMP(3),
        PRIMARY KEY (order_id) NOT ENFORCED
    ) WITH ('connector' = 'postgres-cdc', 'hostname' = '{PG['host']}', 'port' = '{PG['port']}',
            'username' = '{PG['user']}', 'password' = '{PG['password']}', 'database-name' = '{PG['dbname']}',
            'schema-name' = 'public', 'table-name' = 'orders', 'slot.name' = 'flink_lab07',
            'decoding.plugin.name' = 'pgoutput', 'scan.incremental.snapshot.enabled' = 'true')""")
    job = t.execute_sql("INSERT INTO lake.foodrun.orders SELECT * FROM pg_orders")
    client = job.get_job_client()

    def paimon_summary():
        b = table_env(streaming=False, parallelism=1, jars=("paimon", "hadoop"))
        paimon_ddl(b)
        r = rows(b.execute_sql("SELECT COUNT(*), CAST(SUM(amount) AS DOUBLE), "
                               "COUNT(*) FILTER (WHERE status = 'refunded'), COUNT(*) FILTER (WHERE status = 'placed') "
                               "FROM lake.foodrun.orders"))[0]
        return tuple(r), b

    def wait_equal(target, timeout=90):
        for _ in range(timeout // 2):
            time.sleep(2)
            try:
                got, b = paimon_summary()
            except Exception:  # noqa: BLE001  (table has no snapshot yet)
                continue
            if got[0] == target[0] and abs(got[1] - target[1]) < 0.01 and got[2:] == target[2:]:
                return got, b
        return got, b

    src1 = pg_summary()
    got1, _ = wait_equal(src1)
    ok1 = got1[0] == src1[0] and abs(got1[1] - src1[1]) < 0.01
    log(f"1) snapshot phase: Postgres {src1[0]} orders ₹{src1[1]:,.2f} -> Paimon {got1[0]} orders ₹{got1[1]:,.2f}: {ok1}")

    ch = app_changes()
    src2 = pg_summary()
    got2, b = wait_equal(src2)
    ok2 = got2[0] == src2[0] and abs(got2[1] - src2[1]) < 0.01 and got2[2:] == src2[2:]
    log(f"2) app changes while the job runs: {ch}")
    log(f"   Postgres {src2[0]} orders ₹{src2[1]:,.2f}, refunded {src2[2]}, placed {src2[3]}")
    log(f"   Paimon   {got2[0]} orders ₹{got2[1]:,.2f}, refunded {got2[2]}, placed {got2[3]}  -> equal: {ok2}")
    with pg() as c:
        pg_rows = sorted((r[0], r[1], r[2], float(r[3])) for r in c.execute("SELECT order_id, city, status, amount FROM orders"))
    pa_rows = sorted((r[0], r[1], r[2], float(r[3])) for r in rows(b.execute_sql(
        "SELECT order_id, city, status, amount FROM lake.foodrun.orders")))
    ok_rows = pg_rows == pa_rows
    log(f"   row-by-row comparison of all {len(pg_rows)} rows: {ok_rows}")
    snaps = rows(b.execute_sql("SELECT snapshot_id, commit_kind, delta_record_count FROM lake.foodrun.`orders$snapshots`"))
    kinds = {}
    for s in snaps:
        kinds[s[1]] = kinds.get(s[1], 0) + 1
    log(f"3) Paimon snapshots so far: {len(snaps)} {kinds}: one APPEND per checkpoint that had data, "
        "(COMPACT snapshots appear when Paimon merges files)")
    aud = rows(b.execute_sql("SELECT rowkind, COUNT(*) FROM lake.foodrun.`orders$audit_log` GROUP BY rowkind"))
    log(f"   audit_log, rows by change kind (deletes stay as -D records until compaction): {dict(sorted((r[0], r[1]) for r in aud))}")
    client.cancel().result()
    log("4) cancelled the CDC job; the replication slot keeps the WAL position, so a restart resumes where it stopped")
    for _ in range(20):                      # the slot stays "active" for a moment after the job stops
        try:
            with pg() as c:
                c.execute("SELECT pg_drop_replication_slot('flink_lab07')")
            break
        except psycopg.Error:
            time.sleep(1)
    return {"snapshot_ok": ok1, "changes_ok": ok2, "rows_ok": ok_rows}


if __name__ == "__main__":
    r = main()
    sys.exit(0 if all(r.values()) else 1)

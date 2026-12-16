"""Data checks that run after dbt: is the warehouse right, complete and on time?

dbt tests check the *tables* (keys, relationships, SCD2 rules). These check the
*pipeline*: numbers match the source system, data is fresh, today's volume is
plausible, bad-record rate is low, and dbt itself passed. Results go to the
warehouse table ops.dq_results (the dashboard shows them) and to results/.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import duckdb
import psycopg

from pipeline.common import CFG, PG_DSN, ROOT

IST = timezone(timedelta(hours=5, minutes=30))
SLA = CFG["slas"]


def _check(name: str, ok: bool, detail: str, severity: str = "error") -> dict:
    return {"check": name, "passed": bool(ok), "detail": detail, "severity": severity}


def source_totals(day: date) -> tuple[int, float]:
    start = datetime(day.year, day.month, day.day, tzinfo=IST)
    with psycopg.connect(PG_DSN) as con:
        n, rev = con.execute("""SELECT count(*), coalesce(sum(amount) FILTER (WHERE status = 'delivered'), 0)
                                FROM orders WHERE placed_at >= %s AND placed_at < %s""",
                             (start, start + timedelta(days=1))).fetchone()
    return int(n), float(rev)


def run_checks(day: date, now: datetime, wh: duckdb.DuckDBPyConnection, source=source_totals) -> list[dict]:
    res = []
    # 1. reconcile with the source database (independent path)
    src_n, src_rev = source(day)
    wh_n, wh_rev = wh.execute("""SELECT count(*), coalesce(sum(net_revenue), 0) FROM marts.fct_orders
                                 WHERE order_date = ?""", [day]).fetchone()
    res.append(_check("reconcile orders with Postgres", src_n == wh_n and abs(src_rev - float(wh_rev)) < 0.01,
                      f"{day}: source {src_n} orders / ₹{src_rev:,.2f}; warehouse {wh_n} / ₹{float(wh_rev):,.2f}"))
    # 2. freshness
    newest = wh.execute("SELECT max(placed_at) FROM marts.fct_orders").fetchone()[0]
    newest = newest.replace(tzinfo=timezone.utc) if newest and newest.tzinfo is None else newest
    lag = (now - newest).total_seconds() / 3600 if newest else 1e9
    res.append(_check("freshness", lag <= SLA["freshness_hours"],
                      f"newest order {newest:%Y-%m-%d %H:%M} UTC, {lag:.1f} h old (limit {SLA['freshness_hours']} h)"))
    # 3. volume vs trailing days
    rows = wh.execute("""SELECT order_date, sum(all_orders) FROM marts.agg_daily_city
                         WHERE order_date BETWEEN ? - INTERVAL 7 DAY AND ? GROUP BY 1 ORDER BY 1""", [day, day]).fetchall()
    today = next((n for d, n in rows if d == day), 0)
    hist = [n for d, n in rows if d < day]
    if hist:
        mean = sum(hist) / len(hist)
        change = today / mean - 1
        res.append(_check("volume vs trailing mean", abs(change) <= SLA["volume_change_limit"],
                          f"{today} orders vs trailing mean {mean:.0f} ({change:+.0%}, limit ±{SLA['volume_change_limit']:.0%})",
                          "warn"))
    else:
        res.append(_check("volume vs trailing mean", today > 0, f"{today} orders (no history yet)", "warn"))
    # 4. quarantine rate (all time: quarantined rows carry processing time, not event time)
    q = ROOT / CFG["exports_dir"] / "events_quarantine"
    bad = wh.execute("SELECT count(*) FROM read_parquet(?)", [str(q / "*.parquet")]).fetchone()[0] if q.exists() else 0
    good = wh.execute("SELECT count(*) FROM marts.fct_events").fetchone()[0]
    rate = bad / max(good + bad, 1)
    res.append(_check("event quarantine rate", rate <= SLA["max_quarantine_rate"],
                      f"{bad} quarantined of {good + bad} ({rate:.2%}, limit {SLA['max_quarantine_rate']:.0%})"))
    # 5. dbt run results
    rr = ROOT / "warehouse" / "target" / "run_results.json"
    if rr.exists():
        r = json.loads(rr.read_text())["results"]
        failed = [x["unique_id"].split(".")[-1] for x in r if x["status"] in ("fail", "error")]
        res.append(_check("dbt build", not failed, f"{len(r)} nodes, {len(failed)} failed {failed[:3] or ''}".strip()))
    return res


def save(day: date, run_id: str, results: list[dict], wh) -> None:
    wh.execute("CREATE SCHEMA IF NOT EXISTS ops")
    wh.execute("""CREATE TABLE IF NOT EXISTS ops.dq_results (run_id VARCHAR, business_day DATE, check_name VARCHAR,
                  passed BOOLEAN, severity VARCHAR, detail VARCHAR, checked_at TIMESTAMP)""")
    wh.execute("DELETE FROM ops.dq_results WHERE business_day = ?", [day])     # rerun-safe
    for r in results:
        wh.execute("INSERT INTO ops.dq_results VALUES (?, ?, ?, ?, ?, ?, now())",
                   [run_id, day, r["check"], r["passed"], r["severity"], r["detail"]])
    out = ROOT / "results" / f"dq_{day}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False))


def run(day: date, now: datetime, run_id: str) -> dict:
    with duckdb.connect(str(ROOT / CFG["warehouse_db"])) as wh:
        results = run_checks(day, now, wh)
        save(day, run_id, results, wh)
    for r in results:
        print(f"  {'PASS' if r['passed'] else 'FAIL' if r['severity'] == 'error' else 'WARN'}  {r['check']:32} {r['detail']}")
    blocking = [r for r in results if not r["passed"] and r["severity"] == "error"]
    if blocking:
        raise RuntimeError(f"{len(blocking)} blocking data check(s) failed: " + "; ".join(r["check"] for r in blocking))
    return {"checks": len(results), "warnings": sum(not r["passed"] for r in results)}

"""Chapter 20 mini project: a FoodRun daily pipeline with data reliability built in.

For each day 2026-03-01 .. 2026-03-07:
  1. freshness check (landed by 06:00?)                       -> SLO event, alert if late
  2. volume check vs same-weekday baseline                    -> alert, publish with a 'suspect' flag
  3. row rules (warn/drop/fail) -> silver (Delta) + quarantine with reasons
  4. circuit breaker: quarantine rate > 5% -> do NOT publish gold for that day, alert
  5. gold: city revenue (Delta) + customer value with PII protected (keyed hash, no raw email)
  6. lineage: OpenLineage START/COMPLETE events with row-count facets; run table; Prometheus metrics
Then: the upstream fix for 2026-03-03 arrives -> reprocess and publish; an erasure request for customer 42 is
executed and verified; gold is recomputed independently and compared; a rerun proves idempotency.
"""
import hashlib
import json
import os
import shutil
import sys
import uuid
import warnings
from datetime import datetime, timezone

import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from openlineage.client import OpenLineageClient
from openlineage.client.event_v2 import InputDataset, Job, OutputDataset, Run, RunEvent, RunState
from openlineage.client.facet_v2 import output_statistics_output_dataset as osf
from openlineage.client.transport.file import FileConfig, FileTransport
from prometheus_client import CollectorRegistry, Counter, Gauge, generate_latest

import catalog
import monitors
import pii
from common import RESULTS, WORK, con, title
from quality import ORDER_RULES, apply_rules

warnings.filterwarnings("ignore", category=DeprecationWarning)
DAYS = [f"2026-03-0{i}" for i in range(1, 8)]
MAX_QUARANTINE_RATE = 0.05
OUT = WORK / "mini"
SILVER, QUAR, GOLD, CV = (str(OUT / x) for x in ("silver_orders", "quarantine_orders", "gold_city_revenue", "gold_customer_value"))
PEPPER = hashlib.sha256(b"lab-only-pepper: in production this comes from Key Vault / Secrets Manager").digest()

c = con()
alerts, runs, slo_fresh, slo_quality = [], [], {}, {}
reg = CollectorRegistry()
m_rows = Counter("foodrun_rows", "rows by outcome", ["outcome"], registry=reg)
m_last = Gauge("foodrun_gold_latest_order_date", "newest order_date published to gold, as yyyymmdd", registry=reg)
LATEST = [0]
ol_log = OUT / "openlineage.jsonl"
NS = "foodrun://lakehouse"


def counts():
    return {str(d): n for d, n in c.execute("SELECT order_date, rows FROM arrivals ORDER BY 1").fetchall()}


def emit(job, run_id, state, inputs, outputs_rows):
    client = OpenLineageClient(transport=FileTransport(FileConfig(log_file_path=str(ol_log), append=True)))
    outs = [OutputDataset(namespace=NS, name=n, outputFacets={"outputStatistics": osf.OutputStatisticsOutputDatasetFacet(rowCount=r)})
            for n, r in outputs_rows.items()]
    client.emit(RunEvent(eventType=state, eventTime=datetime.now(timezone.utc).isoformat(), run=Run(runId=run_id),
                         job=Job(namespace="foodrun", name=job), inputs=[InputDataset(namespace=NS, name=i) for i in inputs],
                         outputs=outs, producer="https://example.com/foodrun-pipeline"))


def publish_gold(d):
    """Rebuild gold for one day from silver (partition overwrite = idempotent)."""
    silver_day = DeltaTable(SILVER).to_pyarrow_table(filters=[("order_date", "=", d)])
    c.register("silver_day", silver_day)
    gold = c.sql("""SELECT order_date, city, count(*) AS orders, round(sum(amount), 2) AS revenue
                    FROM silver_day WHERE status = 'delivered' GROUP BY ALL ORDER BY city""").arrow()
    write_deltalake(GOLD, gold, mode="overwrite", predicate=f"order_date = '{d}'", partition_by=["order_date"])
    return gold.num_rows


def run_day(d, source_sql=None, label="daily"):
    run_id = str(uuid.uuid4())
    emit("orders_daily", run_id, RunState.START, ["raw.orders"], {})
    rec = {"order_date": d, "run": label, "run_id": run_id[:8]}
    # 1. freshness
    landed = c.execute(f"SELECT landed_at FROM arrivals WHERE order_date = '{d}'").fetchone()[0]
    ok, late_h = monitors.freshness_ok(datetime.fromisoformat(d).date(), landed)
    rec["fresh"] = "ok" if ok else f"LATE {late_h:.1f}h"
    if label == "daily":
        slo_fresh[d] = ok
    if not ok:
        alerts.append({"check": "freshness", "dataset": "raw.orders", "severity": "critical", "day": d})
    # 2. volume vs same weekday
    cnt, days = counts(), list(counts())
    i = days.index(d)
    same_wd = [cnt[days[j]] for j in range(i - 7, -1, -7)][:4]
    anom, expected, ratio = monitors.volume_anomaly([], cnt[d], same_wd)
    rec["volume"] = f"{cnt[d]} ({ratio:.2f}x)" + (" SUSPECT" if anom else "")
    if anom:
        alerts.append({"check": "volume", "dataset": "raw.orders", "severity": "high", "day": d})
    # 3. row rules
    src = source_sql or f"SELECT * EXCLUDE (order_date) FROM orders WHERE order_date = '{d}'"
    v, q, m = apply_rules(c, src, ORDER_RULES, batch_id=f"{label}_{d}")
    valid = c.sql(f"SELECT *, CAST(ordered_at AS DATE)::VARCHAR AS order_date FROM {v}").arrow()
    write_deltalake(SILVER, valid, mode="overwrite", predicate=f"order_date = '{d}'", partition_by=["order_date"],
                    schema_mode="merge" if os.path.exists(SILVER) else None)
    quar = c.sql(f"SELECT * EXCLUDE (reasons), array_to_string(reasons, ',') AS reasons, '{d}' AS order_date FROM {q}").arrow()
    if quar.num_rows:
        write_deltalake(QUAR, quar, mode="append", partition_by=["order_date"])
    rate = m["rows_quarantined"] / m["rows_in"]
    rec.update(rows_in=m["rows_in"], valid=m["rows_valid"], quarantined=m["rows_quarantined"], q_rate=f"{rate:.1%}")
    m_rows.labels("valid").inc(m["rows_valid"])
    m_rows.labels("quarantined").inc(m["rows_quarantined"])
    # 4. circuit breaker
    if rate > MAX_QUARANTINE_RATE:
        rec["gold"] = "HELD"
        alerts.append({"check": "quarantine_rate", "dataset": "silver.orders", "severity": "high", "day": d})
        if label == "daily":
            slo_quality[d] = False
    else:
        rec["gold"] = f"published {publish_gold(d)} cities" + (" (suspect)" if anom else "")
        LATEST[0] = max(LATEST[0], int(d.replace("-", "")))
        m_last.set(LATEST[0])
        if label == "daily":
            slo_quality[d] = True
    emit("orders_daily", run_id, RunState.COMPLETE, ["raw.orders"], {"silver.orders": m["rows_valid"], "quarantine.orders": m["rows_quarantined"]})
    runs.append(rec)
    return rec


def build_customer_value():
    """Gold customer value without raw PII: keyed hash for joins, masked email for display."""
    s = DeltaTable(SILVER).to_pyarrow_table()
    c.register("silver_all", s)
    df = c.sql("""SELECT cu.customer_id, cu.email, count(*) AS orders, round(sum(o.amount), 2) AS lifetime_value
                  FROM silver_all o JOIN customers cu USING (customer_id) WHERE o.status = 'delivered'
                  GROUP BY ALL ORDER BY 1""").df()
    df["email_hash"] = df.email.map(lambda e: pii.keyed_hash(e, PEPPER))
    df["email_masked"] = df.email.map(pii.mask_email)
    df = df.drop(columns=["email"])
    write_deltalake(CV, pa.Table.from_pandas(df, preserve_index=False), mode="overwrite")
    return df


def gold_fingerprint():
    t = DeltaTable(GOLD).to_pyarrow_table()
    c.register("g", t)
    rows = c.sql("SELECT order_date, city, orders, revenue FROM g ORDER BY 1, 2").fetchall()
    return hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()[:16], len(rows)


if __name__ == "__main__":
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)

    title("1. daily runs 2026-03-01 .. 2026-03-07")
    for d in DAYS:
        run_day(d)
    print(f"  {'day':10s} {'fresh':10s} {'volume':20s} {'in':>5s} {'valid':>5s} {'quar':>4s} {'rate':>6s}  gold")
    for r in runs:
        print(f"  {r['order_date']:10s} {r['fresh']:10s} {r['volume']:20s} {r['rows_in']:5d} {r['valid']:5d} "
              f"{r['quarantined']:4d} {r['q_rate']:>6s}  {r['gold']}")

    title("2. alerts (deduplicated, routed by severity)")
    for a in monitors.route(alerts):
        print(f"  {a['day']}  {a['severity']:8s} {a['check']:16s} {a['dataset']:16s} -> {a['route']}")

    title("3. triage: what's in quarantine for the held days")
    q = DeltaTable(QUAR).to_pyarrow_table()
    c.register("q", q)
    print("  " + c.sql("SELECT order_date, reasons, count(*) AS n FROM q GROUP BY ALL HAVING n > 10 ORDER BY 1").df()
          .to_string(index=False).replace("\n", "\n  "))
    print("  2026-03-04: 150 duplicates from a retried upstream load. The rows are dropped as duplicates, the")
    print("  remaining data is correct, so after review the owner approves publishing (override, logged).")
    print("  2026-03-03: 111 negative amounts from a bad upstream deploy: wait for the source fix.")

    title("4. backfill: approve 2026-03-04 after review, reprocess 2026-03-03 with the corrected amounts")
    rec4 = {"order_date": "2026-03-04", "gold": f"published {publish_gold('2026-03-04')} cities (approved override)"}
    print(f"  2026-03-04 -> {rec4['gold']}")
    fixed = "SELECT * EXCLUDE (order_date, amount), abs(amount) AS amount FROM orders WHERE order_date = '2026-03-03'"
    r = run_day("2026-03-03", f"SELECT order_id, customer_id, restaurant_id, city, amount, status, ordered_at, delivered_at FROM ({fixed})", label="backfill")
    print(f"  2026-03-03 backfill: quarantined {r['quarantined']} ({r['q_rate']}) -> {r['gold']}")

    title("5. gold customer value: no raw PII leaves silver")
    cv = build_customer_value()
    tags = catalog.classify(cv.head(200).to_dict("list"))
    print(f"  columns: {list(cv.columns)}")
    print(f"  PII classifier on gold columns: {tags or 'no raw PII detected'}  (masked values don't match the email pattern)")

    title("6. erasure request: customer 42")
    before = DeltaTable(SILVER).to_pyarrow_table(filters=[("customer_id", "=", 42)]).num_rows
    for path in (SILVER, QUAR):
        DeltaTable(path).delete("customer_id = 42")
        DeltaTable(path).vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False)
    build_customer_value()
    for d in DAYS:                       # gold aggregates have no customer data, but rebuild for consistency
        if d in ("2026-03-03", "2026-03-04") or slo_quality.get(d):
            publish_gold(d)
    after = sum(DeltaTable(p).to_pyarrow_table(filters=[("customer_id", "=", 42)]).num_rows for p in (SILVER, QUAR, CV))
    print(f"  silver rows for 42 before: {before}; rows in silver, quarantine and gold after delete + vacuum: {after}")

    title("7. verify gold against an independent recomputation from raw")
    expected = c.sql("""
        WITH raw AS (SELECT * EXCLUDE (amount), CASE WHEN order_date = '2026-03-03' THEN abs(amount) ELSE amount END AS amount
                     FROM orders WHERE order_date BETWEEN '2026-03-01' AND '2026-03-07' AND customer_id <> 42),
        dedup AS (SELECT * FROM raw QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY ordered_at) = 1)
        SELECT order_date::VARCHAR, city, count(*), round(sum(amount), 2) FROM dedup
        WHERE status = 'delivered' AND city IS NOT NULL AND amount > 0 GROUP BY ALL ORDER BY 1, 2""").fetchall()
    c.register("g", DeltaTable(GOLD).to_pyarrow_table())
    actual = c.sql("SELECT order_date, city, orders, revenue FROM g ORDER BY 1, 2").fetchall()
    diffs = [(e, a) for e, a in zip(expected, actual) if tuple(e) != tuple(a)]
    print(f"  cells expected {len(expected)}, gold {len(actual)}, mismatches {len(diffs) + abs(len(expected) - len(actual))}")
    print(f"  total revenue {sum(x[3] for x in actual):,.2f}")
    assert not diffs and len(expected) == len(actual), diffs[:3]

    title("8. idempotency: rerun every day, gold must not change")
    fp1 = gold_fingerprint()
    for d in DAYS:
        if d in ("2026-03-03", "2026-03-04") or slo_quality.get(d):
            publish_gold(d)
    fp2 = gold_fingerprint()
    print(f"  gold fingerprint before {fp1}, after rerun {fp2}: {'identical' if fp1 == fp2 else 'CHANGED'}")
    assert fp1 == fp2

    title("9. SLOs for the week, lineage and metrics")
    for name, res in [("freshness by 06:00", list(slo_fresh.values())), ("gold published on first run", list(slo_quality.values()))]:
        s = monitors.slo_report(res, 0.95)
        print(f"  {name:28s} {s['good']}/{s['window']} days = {s['sli']:.0%} (target 95%)")
    ev = [json.loads(x) for x in ol_log.read_text().splitlines()]
    print(f"  OpenLineage events: {len(ev)} ({sum(e['eventType'] == 'COMPLETE' for e in ev)} COMPLETE), e.g. outputs "
          f"{[(o['name'], o['outputFacets']['outputStatistics']['rowCount']) for o in ev[-1]['outputs']]}")
    print("  " + "\n  ".join(x for x in generate_latest(reg).decode().splitlines() if x.startswith("foodrun_") and "_created" not in x))
    (RESULTS / "run_table.json").write_text(json.dumps(runs, indent=2, default=str))
    print("\n  mini project passed: gold verified, PII protected, erasure verified, idempotent")

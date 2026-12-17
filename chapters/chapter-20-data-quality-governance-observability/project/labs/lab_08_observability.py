"""Lab 08: observing pipelines and data: structured logs, a run table, Prometheus metrics, freshness and
volume monitors (naive vs seasonality-aware), a distribution monitor, SLOs with error budgets, alert routing."""
import io
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest  # noqa: E402

import monitors  # noqa: E402
from common import con, title  # noqa: E402

c = con()

title("1. structured logs: one JSON object per event, with run context")
buf = io.StringIO()
log = monitors.get_logger("foodrun.orders_daily", buf)
run_id = str(uuid.uuid4())[:8]
ctx = {"pipeline": "orders_daily", "run_id": run_id, "order_date": "2026-03-04"}
log.info("started", extra={"ctx": ctx})
log.info("loaded", extra={"ctx": {**ctx, "rows_in": 1327, "rows_valid": 1174, "rows_quarantined": 153, "duration_s": 41.2}})
log.warning("quarantine rate high", extra={"ctx": {**ctx, "quarantine_rate": 0.115, "threshold": 0.02}})
print("  " + buf.getvalue().strip().replace("\n", "\n  "))
print("  Searchable by run_id/order_date in CloudWatch Logs Insights, Azure Log Analytics (KQL), Loki or Datadog.")
print("  Never log PII or secrets; log counts, ids and timings.")

title("2. a run table: every run's outcome, row counts and timings")
runs = c.sql("""SELECT order_date, landed_at, rows,
                       landed_at + INTERVAL (20 + rows / 100) SECOND AS finished_at
                FROM arrivals ORDER BY order_date""").df()
print(runs.tail(4).to_string(index=False))

title("3. metrics in Prometheus format (scraped, graphed in Grafana, alerted on)")
reg = CollectorRegistry()
rows_c = Counter("foodrun_rows_processed", "Rows processed", ["pipeline", "outcome"], registry=reg)
fresh_g = Gauge("foodrun_table_last_success_timestamp_seconds", "Last successful load", ["table"], registry=reg)
dur_h = Histogram("foodrun_run_duration_seconds", "Run duration", ["pipeline"], buckets=(30, 60, 120, 300), registry=reg)
rows_c.labels("orders_daily", "valid").inc(1174)
rows_c.labels("orders_daily", "quarantined").inc(153)
fresh_g.labels("silver.orders").set(runs.finished_at.iloc[-1].timestamp())
dur_h.labels("orders_daily").observe(41.2)
text = generate_latest(reg).decode()
print("  " + "\n  ".join(line for line in text.splitlines() if line.startswith("foodrun_") and "bucket" not in line and "_created" not in line))
print("  Alert rule example: time() - foodrun_table_last_success_timestamp_seconds > 8*3600  -> stale table")

title("4. freshness monitor (SLA: a day's data lands by 06:00 the next morning)")
late = []
for r in runs.itertuples():
    ok, hours = monitors.freshness_ok(r.order_date, r.landed_at.to_pydatetime())
    if not ok:
        late.append(r.order_date)
        print(f"  {str(r.order_date)[:10]}: LATE by {hours:.1f} h (landed {r.landed_at:%H:%M})")
print(f"  {len(runs) - len(late)} of {len(runs)} days on time")

title("5. volume monitor: naive z-score vs same-weekday baseline")
counts = dict(zip(runs.order_date.astype(str), runs.rows))
days = list(counts)
print("  day         rows  z(last 14d)  naive  weekday-median  ratio  seasonal")
for i in range(14, len(days)):
    d = days[i]
    hist = [counts[x] for x in days[i - 14:i]]
    same_wd = [counts[days[j]] for j in range(i - 7, -1, -7)][:4]
    z = monitors.zscore(hist, counts[d])
    anom, expected, ratio = monitors.volume_anomaly(hist, counts[d], same_wd)
    if i >= len(days) - 9:
        print(f"  {d}  {counts[d]:5d}  {z:+10.2f}  {'ALERT' if abs(z) > 2 else 'ok':5s}  {expected:14.0f}  {ratio:5.2f}  {'ALERT' if anom else 'ok'}")
print("  Both flag 2026-03-06, the upstream outage the row checks missed in lab 01. But weekends are ~25% busier,")
print("  so the naive score sits near +1.9 on a normal Saturday (2026-02-28): a 1.8-sigma threshold would page every")
print("  weekend, and a real weekend drop would hide inside the spread. The same-weekday ratio stays near 1.0 on")
print("  normal days whatever the weekday.")

title("6. distribution monitor: share of non-positive amounts and mean amount per day")
dist = c.sql("""SELECT order_date, round(avg((amount <= 0)::INT) * 100, 2) AS nonpos_pct, round(avg(amount), 1) AS mean_amount
                FROM orders WHERE order_date >= '2026-02-28' GROUP BY 1 ORDER BY 1""").df()
print("  " + dist.to_string(index=False).replace("\n", "\n  "))
print("  The 2026-03-03 sign bug moves both. Monitoring a few cheap statistics per column (null %, distinct,")
print("  min/max/mean, category shares) is what Monte Carlo, Soda anomaly checks and Lakehouse Monitoring automate.")

title("7. SLOs and error budgets (last 30 days)")
window = runs.tail(30)
fresh = [monitors.freshness_ok(r.order_date, r.landed_at.to_pydatetime())[0] for r in window.itertuples()]
quality_ok = [str(d)[:10] not in ("2026-03-03", "2026-03-04") for d in window.order_date]   # days a gate failed (labs 02-04)
for name, res, target in [("freshness: silver.orders ready by 06:00", fresh, 0.95),
                          ("quality: no blocking check failed", quality_ok, 0.95)]:
    s = monitors.slo_report(res, target)
    print(f"  {name:42s} SLI {s['sli']:.1%} vs target {s['target']:.0%}; budget {s['budget_events']} bad days, "
          f"used {s['bad_events']} ({s['budget_used_pct']}%)")
print("  Freshness used 67% of its budget with one late day. Quality spent 133%: over budget, so reliability")
print("  work (fix the deploy process that caused the sign bug, make loads idempotent) comes before new features.")

title("8. alert routing: severity decides who gets woken up")
alerts = [{"check": "freshness", "dataset": "silver.orders", "severity": "critical", "day": "2026-03-07"},
          {"check": "volume", "dataset": "raw.orders", "severity": "high", "day": "2026-03-06"},
          {"check": "volume", "dataset": "raw.orders", "severity": "high", "day": "2026-03-06"},
          {"check": "orphan_customers", "dataset": "silver.orders", "severity": "warning", "day": "2026-03-06"},
          {"check": "row_count", "dataset": "mart_city_revenue", "severity": "info", "day": "2026-03-06"}]
for a in monitors.route(alerts):
    print(f"  {a['severity']:8s} {a['check']:16s} {a['dataset']:18s} -> {a['route']}")
print("  5 raw alerts, 4 after dedup. Page only for SLO-threatening problems with a runbook link; everything")
print("  else goes to a channel or a ticket, or alert fatigue makes people ignore the pages that matter.")

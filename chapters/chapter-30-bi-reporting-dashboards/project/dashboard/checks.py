"""Tests a dashboard must pass before anyone sees it (run after every refresh).

1. Reconciliation: dashboard totals == totals computed from raw files another way.
2. Rollup parity: the fast rollup table gives the same numbers as the fact table.
3. Freshness: the newest data is recent enough (here vs a pretend 'now').
4. Sanity ranges: rates between 0 and 1, AOV inside a plausible band, no negative revenue.
5. Completeness: every day in the range has a row (no silent gaps).
Each returns (name, passed, detail). checks.py --break shows them failing.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "metrics"), str(ROOT / "gold")]
from build_gold import RAW, connect  # noqa: E402
from semantic import Layer  # noqa: E402


def reconcile(payload: dict) -> tuple[str, bool, str]:
    """Week net revenue on the dashboard vs pandas on the raw CSV (independent path)."""
    o = pd.read_csv(RAW / "orders.csv", parse_dates=["order_time"])
    status = o.order_id.map(lambda i: "cancelled" if i % 20 == 0 else "refunded" if i % 50 == 7 else "delivered")
    wk = pd.Timestamp(payload["week"])
    in_wk = (o.order_time >= wk) & (o.order_time < wk + pd.Timedelta(days=7))
    raw_rev = round(float(o[in_wk & (status == "delivered")].amount.sum()), 2)
    dash_rev = round([k for k in payload["cities"]["All"]["kpis"] if k["key"] == "net_revenue"][0]["value"], 2)
    return "reconcile net revenue to raw", abs(raw_rev - dash_rev) < 0.01, f"dashboard {dash_rev:,.2f} vs raw {raw_rev:,.2f}"


def rollup_parity(con) -> tuple[str, bool, str]:
    a = con.execute("SELECT city, SUM(net_revenue) r FROM agg_daily_city GROUP BY 1 ORDER BY 1").df()
    b = Layer().query(["net_revenue"], by=["city"], con=con).rename(columns={"net_revenue": "r"})
    diff = (a.set_index("city").r.astype(float) - b.set_index("city").r.astype(float)).abs().max()
    return "rollup == fact via semantic layer", diff < 0.01, f"max diff {diff:.4f}"


def freshness(con, now: datetime, max_lag_hours: int = 26) -> tuple[str, bool, str]:
    max_ts = con.execute("SELECT max_order_ts FROM meta_load").fetchone()[0]
    lag = (now - max_ts).total_seconds() / 3600
    return "freshness", lag <= max_lag_hours, f"newest order {max_ts}, lag {lag:.1f} h (limit {max_lag_hours} h)"


def sanity(payload: dict) -> tuple[str, bool, str]:
    bad = []
    for city, c in payload["cities"].items():
        for k in c["kpis"]:
            if "rate" in k["key"] and not 0 <= k["value"] <= 1:
                bad.append(f"{city} {k['key']}={k['value']}")
            if k["key"] == "aov" and k["value"] == k["value"] and not 100 <= k["value"] <= 2000:
                bad.append(f"{city} aov={k['value']}")
            if k["key"] == "net_revenue" and k["value"] < 0:
                bad.append(f"{city} negative revenue")
    return "sanity ranges", not bad, "; ".join(bad) or "all KPIs in range"


def completeness(payload: dict) -> tuple[str, bool, str]:
    days = pd.to_datetime([d[0] for d in payload["cities"]["All"]["daily"]])
    expected = pd.date_range(days.min(), days.max(), freq="D")
    missing = sorted(set(expected) - set(days))
    return "no missing days", not missing, f"{len(missing)} missing" + (f": {missing[:3]}" if missing else "")


def run_all(payload: dict, now: datetime | None = None) -> list[tuple[str, bool, str]]:
    con = connect()
    max_ts = con.execute("SELECT max_order_ts FROM meta_load").fetchone()[0]
    now = now or (max_ts + timedelta(hours=2))   # pretend the job ran 2 hours after the last order
    return [reconcile(payload), rollup_parity(con), freshness(con, now), sanity(payload), completeness(payload)]


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "dashboard"))
    import build_dashboard
    payload = build_dashboard.build()
    if "--break" in sys.argv:   # simulate three classic incidents
        payload["cities"]["All"]["kpis"][0]["value"] *= 1.03           # a filter changed upstream
        payload["cities"]["All"]["daily"].pop(10)                      # a day failed to load
        results = run_all(payload, now=datetime(2026, 11, 20))         # pipeline stuck for days
    else:
        results = run_all(payload)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:34} {detail}")
    sys.exit(0 if all(r[1] for r in results) else 1)

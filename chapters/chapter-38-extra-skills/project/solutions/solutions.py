"""Chapter 38 solutions for exercises 1-6. Each one checks itself.

    python solutions/solutions.py
"""
from __future__ import annotations

import json
import random
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
import polars as pl  # noqa: E402

from common.data import write  # noqa: E402
from compliance.hipaa import deidentify, generalize_age, k_anonymity  # noqa: E402
from compliance.pci import Vault, find_pans  # noqa: E402

passed = []


def ok(n: int, msg: str) -> None:
    passed.append(n)
    print(f"Exercise {n}: {msg}")


# ---------- 1. Polars with a percentile, checked against DuckDB ----------
def ex1() -> None:
    path = str(write(1_000_000))
    pol = (pl.scan_parquet(path).filter(pl.col("status") == "delivered")
             .group_by("city").agg(pl.col("delivery_min").quantile(0.9, interpolation="linear").alias("p90"))
             .sort("city").collect())
    duck = duckdb.sql(f"""SELECT city, quantile_cont(delivery_min, 0.9) AS p90 FROM '{path}'
                         WHERE status = 'delivered' GROUP BY city ORDER BY city""").pl()
    diff = (pol["p90"] - duck["p90"]).abs().max()
    assert diff < 1e-9, diff
    worst = pol.sort("p90", descending=True).row(0)
    ok(1, f"p90 delivery minutes match between Polars and DuckDB (max diff {diff:.1e}); slowest city {worst[0]} at {worst[1]:.1f} min")


# ---------- 2. choose the engine ----------
def choose_engine(data_gb: float, machine_gb: float, needs_cluster_features: bool = False,
                  team_on_spark: bool = False, interactive_sql: bool = False) -> str:
    """A rule of thumb, not a law. Single-node engines stream data larger than RAM for many
    queries, but joins and sorts of data far bigger than one machine belong on a cluster."""
    if needs_cluster_features or data_gb > 10 * machine_gb:
        return "spark"
    if team_on_spark and data_gb > machine_gb:
        return "spark"
    return "duckdb" if interactive_sql else "polars"


def ex2() -> None:
    cases = [((2, 16), {}, "polars"), ((2, 16), {"interactive_sql": True}, "duckdb"),
             ((60, 16), {}, "polars"), ((60, 16), {"team_on_spark": True}, "spark"),
             ((500, 64), {}, "polars"), ((2000, 64), {}, "spark"), ((5, 16), {"needs_cluster_features": True}, "spark")]
    for (d, m), kw, want in cases:
        assert choose_engine(d, m, **kw) == want, (d, m, kw)
    ok(2, f"engine rules give the expected answer for {len(cases)} workloads (e.g. 60 GB on a 16 GB laptop -> polars, streaming)")


# ---------- 3. tokenize a card column and prove no PAN is left ----------
def ex3() -> None:
    rng = random.Random(3)
    pans = ["4111111111111111", "5555555555554444", "378282246310005"]
    rows = [{"payment_id": i, "card": rng.choice(pans), "note": rng.choice(["", "ok", f"cust said card {rng.choice(pans)}"])}
            for i in range(500)]
    v = Vault()
    from compliance.pci import redact_text
    out = [{"payment_id": r["payment_id"], "card_token": v.tokenize(r["card"]), "note": redact_text(r["note"])[0]} for r in rows]
    leaked = sum(len(find_pans(json.dumps(o))) for o in out)
    tokens = {o["card_token"] for o in out}
    assert leaked == 0 and len(tokens) == 3
    ok(3, f"500 payments tokenized to {len(tokens)} tokens; notes masked; card numbers left in output: {leaked}")


# ---------- 4. reach k >= 5 with the least information lost ----------
def ex4() -> None:
    rng = random.Random(4)
    zips = ["560034", "560095", "600020", "10001", "94110", "50001"]
    people = [{"mrn": i, "name": "x", "street": "x", "phone": "x", "email": "x",
               "dob": date(1940 + rng.randint(0, 60), rng.randint(1, 12), 1), "zip": rng.choice(zips),
               "order_date": date(2026, 12, 2), "diet_code": "LOW-NA"} for i in range(300)]
    base = [deidentify(p, date(2026, 12, 16)) for p in people]
    strategies = {
        "10-year bands": [{**b, "age": generalize_age(b["age"])} for b in base],
        "20-year bands": [{**b, "age": f"{(b['age'] // 20) * 20}-{(b['age'] // 20) * 20 + 19}"} for b in base],
        "10-year bands, no zip3": [{**b, "age": generalize_age(b["age"]), "zip3": "*"} for b in base],
    }
    res = {}
    for name, rows in strategies.items():
        k, groups = k_anonymity(rows, ["age", "zip3", "order_year"])
        suppressed = sum(c for c in groups.values() if c < 5)
        res[name] = (k, suppressed)
    best = min(res, key=lambda s: (res[s][1], s))
    assert res["10-year bands, no zip3"][1] <= res["10-year bands"][1]
    ok(4, "rows to suppress for k>=5: " + ", ".join(f"{s} {v[1]}" for s, v in res.items()) + f"; least loss: {best}")


# ---------- 5. a sturdier Excel parser ----------
def ex5() -> None:
    from openpyxl import Workbook

    from ingestion import parse_excel as P
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "v2.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "Orders"
        for i, t in enumerate(["Partner X", "", "Report run 16-Dec-2026", "", ""], start=1):
            ws.cell(i, 1, t or None)
        ws.append(["Order", None, "Outlet", None, "Amount (INR)", None])
        ws.append(["ID", "Date", "City", "Outlet code", "Gross", "Discount"])
        total = 0.0
        for i in range(20):
            g = 100.0 + i
            total += g
            ws.append([f"X-{i}", datetime(2026, 12, 1 + i % 10) if i % 2 else f"{1 + i % 10:02d}/12/2026",
                       "Pune", "PUN-01", f"₹{g:,.2f}", 0])
        ws.append(["TOTAL (all outlets)", None, None, None, total, 0])
        wb.save(p)
        # The default rule only knows 'Grand Total', so the TOTAL row is read as an order and its empty date fails.
        try:
            P.parse(p)
            first_try = "parsed"
        except ValueError as e:
            first_try = f"failed: {e}"
        r = P.parse(p, total_pattern=r"(grand\s+)?total\b")
        parsed = r["parsed_total"]
        assert first_try.startswith("failed") and r["reconciled"] and len(r["rows"]) == 20 and abs(parsed - total) < 0.01
    ok(5, f"header found below 5 title rows; '₹' amounts parsed; default rule {first_try!r}; "
          f"with total_pattern the 20 rows reconcile: {parsed:,.2f} = {total:,.2f}")


# ---------- 6. quarantine bad fixed-width records ----------
def ex6() -> None:
    from ingestion.make_messy_files import LAYOUT, make
    make()
    src = (ROOT / "data" / "inbox" / "settlement_20261215.dat").read_text().splitlines()
    width = max(start + length - 1 for _, start, length in LAYOUT)
    damaged = src[:5] + [src[5][:30]] + src[6:]                                  # one record cut short
    damaged[10] = damaged[10][:29] + "00000ABC1234" + damaged[10][41:]           # letters in an amount
    good, quarantine = [], []
    for i, ln in enumerate(damaged[1:-1], start=2):
        amt = ln[29:41]
        if len(ln) != width or not amt.isdigit():
            quarantine.append((i, "short record" if len(ln) != width else "non-numeric amount"))
        else:
            good.append(ln)
    want_n = int(damaged[-1][1:10])
    assert len(quarantine) == 2 and len(good) == want_n - 2
    ok(6, f"{len(good)} good records, {len(quarantine)} quarantined {quarantine}; trailer says {want_n}, "
          f"so the file is held until the partner resends")


if __name__ == "__main__":
    for fn in (ex1, ex2, ex3, ex4, ex5, ex6):
        fn()
    print(f"{len(passed)}/6 solutions passed")

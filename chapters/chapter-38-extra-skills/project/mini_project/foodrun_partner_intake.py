"""Mini project: FoodRun partner intake. Messy enterprise files in, trusted tables out, with proof.

  1. pull      SFTP with a pinned host key, a manifest, stable-size and checksum checks
  2. parse     Excel report (title rows, merged headers, subtotals), cp1252 CSV, fixed-width file
  3. reconcile each file against its own control totals (Grand Total, trailer count and sum)
  4. protect   find card numbers in free text with Luhn, mask them before anything is stored
  5. load      Polars frames into DuckDB tables (Arrow, no copies), with a load_id per run
  6. evidence  a hash-chained load log (who loaded what, when, with which checks)

    python mini_project/foodrun_partner_intake.py
Writes data/intake.duckdb and results/intake_report.md.
"""
from __future__ import annotations

import asyncio
import getpass
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import polars as pl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from compliance.audit_log import ChangeLog  # noqa: E402
from compliance.pci import redact_text  # noqa: E402
from ingestion import make_messy_files  # noqa: E402
from ingestion.parse_excel import parse  # noqa: E402
from ingestion.parse_legacy import parse_csv, parse_fixed  # noqa: E402
from ingestion.sftp_pull import lab as sftp_lab  # noqa: E402


def main() -> dict:
    make_messy_files.make()
    inbox = ROOT / "data" / "inbox"
    runs = asyncio.run(sftp_lab(inbox))
    pulled = runs[0]["pulled"]

    xl = parse(inbox / "partner_orders_2026-12.xlsx")
    refunds = parse_csv(inbox / "legacy_refunds.csv")
    settle = parse_fixed(inbox / "settlement_20261215.dat")

    masked = 0
    for r in refunds["rows"]:
        r["reason"], n = redact_text(r["reason"])
        masked += n

    load_id = uuid.uuid4().hex[:12]
    loaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    orders = pl.DataFrame(xl["rows"]).with_columns(pl.lit(load_id).alias("load_id"))
    refunds_df = pl.DataFrame(refunds["rows"]).with_columns(pl.lit(load_id).alias("load_id"))
    settle_df = pl.DataFrame(settle["records"]).with_columns(pl.lit(load_id).alias("load_id"))

    checks = {
        "excel reconciles to Grand Total": xl["reconciled"],
        "settlement trailer count": settle["count_ok"],
        "settlement trailer amount": settle["total_ok"],
        "no card numbers stored": not any(c.isdigit() and len(c) >= 13 for r in refunds["rows"] for c in r["reason"].split()),
        "order ids unique": orders["order_id"].n_unique() == orders.height,
    }
    ok = all(checks.values())

    db = duckdb.connect(str(ROOT / "data" / "intake.duckdb"))
    if ok:  # write-audit-publish: nothing is published unless every check passed
        for name, df in [("partner_orders", orders), ("refunds", refunds_df), ("settlements", settle_df)]:
            db.register("incoming", df)
            db.execute(f"CREATE TABLE IF NOT EXISTS {name} AS SELECT * FROM incoming WHERE false")
            db.execute(f"INSERT INTO {name} SELECT * FROM incoming")
            db.unregister("incoming")
    city = db.sql("""SELECT city, COUNT(*) orders, ROUND(SUM(gross - discount), 2) net
                     FROM partner_orders WHERE load_id = ? GROUP BY city ORDER BY city""", params=[load_id]).fetchall() if ok else []

    log = ChangeLog()
    log.append(load_id=load_id, at=loaded_at, by=getpass.getuser(), files=pulled, checks=checks, published=ok)
    report = [
        "# FoodRun partner intake report", "",
        f"load_id `{load_id}` at {loaded_at}", "",
        "## Files", "",
        f"- SFTP pulled {len(pulled)} files; second pull skipped {len(runs[1]['skipped_known'])} already-loaded files; "
        f"a still-uploading file was skipped ({runs[2]['skipped_unstable']}); a corrupted file was rejected ({runs[2]['bad_checksum']}); "
        f"unknown host key: {runs[3]['unknown_host_key']}",
        f"- Excel: {len(xl['rows'])} orders kept; skipped {xl['skipped']}; "
        f"parsed total {xl['parsed_total']:,.2f} vs Grand Total {xl['grand_total']:,.2f}",
        f"- Legacy CSV: encoding {refunds['encoding']}, delimiter '{refunds['delimiter']}', {len(refunds['rows'])} refunds, "
        f"{masked} card numbers masked in free text",
        f"- Fixed-width: business date {settle['business_date']}, {len(settle['records'])} records, total INR {settle['total_inr']:,.2f}", "",
        "## Checks", "", *[f"- [{'x' if v else ' '}] {k}" for k, v in checks.items()], "",
        f"**{'PUBLISHED' if ok else 'NOT PUBLISHED'}**", "",
        "## Net partner orders by city", "", "| city | orders | net INR |", "|---|---:|---:|",
        *[f"| {c} | {n} | {v:,.2f} |" for c, n, v in city], "",
        f"Load log entry hash: `{log.entries[-1]['hash'][:16]}...` (chain intact: {log.verify() == []})",
    ]
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "intake_report.md").write_text("\n".join(report) + "\n")
    print("\n".join(report[6:]))
    return {"ok": ok, "checks": checks, "masked": masked, "pulled": pulled}


if __name__ == "__main__":
    sys.exit(0 if main()["ok"] else 1)

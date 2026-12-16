"""Exercise 3: write-audit-publish for the warehouse.

    python solutions/wap.py --day 2026-12-07              # build privately, check, publish if green
    python solutions/wap.py --day 2026-12-07 --break      # same, with a check forced to fail: prod untouched

write   : copy the live warehouse to a private file and run dbt build against the copy
audit   : run the quality gate against the copy
publish : os.replace(copy, live): one atomic rename, so readers see the old or the new file, never half

The same idea in the cloud: Snowflake zero-copy CLONE + ALTER TABLE SWAP WITH, BigQuery
dataset copy + view switch, Iceberg/Nessie branches, Delta shallow clones, dbt "blue/green" schemas.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from pipeline import quality  # noqa: E402
from pipeline.run import run_now  # noqa: E402

LIVE = ROOT / "warehouse" / "foodrun.duckdb"
STAGE = ROOT / "warehouse" / "foodrun_staging.duckdb"


def snapshot(path: Path) -> tuple:
    with duckdb.connect(str(path), read_only=True) as c:
        return c.execute("SELECT count(*), round(sum(net_revenue), 2) FROM marts.fct_orders").fetchone()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", required=True, type=date.fromisoformat)
    ap.add_argument("--break", dest="broken", action="store_true")
    a = ap.parse_args()
    before = snapshot(LIVE)
    print(f"live warehouse before: {before[0]} orders, ₹{before[1]:,.2f}")

    shutil.copyfile(LIVE, STAGE)                                                  # WRITE
    dbt = Path(sys.executable).with_name("dbt")
    env = dict(os.environ, FOODRUN_WAREHOUSE=str(STAGE), FOODRUN_EXPORTS=str(ROOT / "warehouse" / "exports"),
               DO_NOT_TRACK="1")
    subprocess.run([str(dbt) if dbt.exists() else "dbt", "build", "--profiles-dir", ".", "--quiet"],
                   cwd=ROOT / "warehouse", env=env, check=True)
    print("write: dbt build into the private copy ok")

    source = quality.source_totals                                                # AUDIT
    if a.broken:
        source = lambda d: (lambda n, r: (n + 1, r))(*quality.source_totals(d))  # noqa: E731  pretend Postgres has one more order
    with duckdb.connect(str(STAGE)) as st:
        results = quality.run_checks(a.day, run_now(a.day), st, source=source)
    failed = [r for r in results if not r["passed"] and r["severity"] == "error"]
    for r in results:
        print(f"audit: {'PASS' if r['passed'] else 'FAIL'}  {r['check']}")

    if failed:                                                                    # PUBLISH (or not)
        STAGE.unlink()
        after = snapshot(LIVE)
        print(f"not published: {len(failed)} check(s) failed; live warehouse unchanged: {after == before}")
        return 1
    os.replace(STAGE, LIVE)
    print(f"published atomically; live warehouse now: {snapshot(LIVE)[0]} orders")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

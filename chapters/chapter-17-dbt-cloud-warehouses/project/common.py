"""Helpers for Chapter 17 labs: run dbt as a subprocess, query the DuckDB warehouse, reset to a known state."""
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DBT_DIR = HERE / "foodrun_dbt"
DB = HERE / "work" / "foodrun.duckdb"
ENV = dict(os.environ, DBT_PROFILES_DIR=str(DBT_DIR), FOODRUN_DUCKDB=str(DB), DBT_SEND_ANONYMOUS_USAGE_STATS="false",
           DBT_USE_COLORS="false")


def dbt(*args, show=None, check=True):
    """Run a dbt command. show: list of substrings; matching output lines are printed (timestamps stripped)."""
    r = subprocess.run([str(Path(sys.executable).parent / "dbt"), *args], cwd=DBT_DIR, env=ENV, capture_output=True, text=True)
    out = [re.sub(r"^\d\d:\d\d:\d\d\s+", "", re.sub(r"\x1b\[[0-9;]*m", "", l)) for l in r.stdout.splitlines()]
    if show:
        for l in out:
            if any(s in l for s in show):
                print("    " + l.strip())
    if check and r.returncode != 0 and "--fail-ok" not in args:
        print("\n".join(out[-30:]))
        raise SystemExit(f"dbt {' '.join(args)} failed")
    return out, r.returncode


def ingest(step):
    subprocess.run([sys.executable, str(HERE / "ingest.py"), step], check=True, env=ENV, capture_output=True)


def q(sql):
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def reset():
    """Fresh warehouse with day 1 raw data and nothing built."""
    for p in [DB, Path(str(DB) + ".wal")]:
        p.unlink(missing_ok=True)
    ingest("day1")

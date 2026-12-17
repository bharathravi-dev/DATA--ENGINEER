"""Lab 04 (lesson 04): the testing pyramid for pipelines, run as CI stages.

A small FoodRun pipeline (pipeline_under_test.py) is tested at three levels:
  unit         pure functions, milliseconds, many tests
  integration  the whole pipeline on fixture files with DuckDB, seconds, a few tests
  data tests   checks on the OUTPUT of a real run (keys, nulls, reconciliation), every run, also in production
Then a bug is introduced and we see which layer catches it, and how fast.
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import title

STAGES = [("unit", "tests/pyramid/test_unit.py"), ("integration", "tests/pyramid/test_integration.py"),
          ("data", "tests/pyramid/test_data.py")]


def ci(env=None):
    import os
    e = dict(os.environ, **(env or {}))
    rows = []
    for name, path in STAGES:
        t = time.perf_counter()
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", path], cwd=ROOT,
                           capture_output=True, text=True, env=e)
        secs = time.perf_counter() - t
        summary = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
        rows.append((name, r.returncode == 0, secs, summary))
        print(f"  {name:<12} {'PASS' if r.returncode == 0 else 'FAIL'}  {secs:5.2f}s  {summary}")
        if r.returncode != 0:
            print("  -> pipeline stops here (fail fast); later stages don't run")
            break
    return rows


title("1. CI on a healthy pipeline")
rows = ci()
assert all(ok for _, ok, _, _ in rows)

title("2. Bug A: refunds added instead of subtracted (logic bug)")
ci({"PIPELINE_BUG": "refund_sign"})
title("3. Bug B: join to restaurants drops orders from new restaurants (integration bug)")
ci({"PIPELINE_BUG": "inner_join"})
title("4. Bug C: upstream sends duplicates; code is 'correct' but the data isn't (data bug)")
ci({"PIPELINE_BUG": "upstream_dupes"})
print("\n  Each layer catches what the one below can't. Unit tests are cheap, so have many; integration tests")
print("  catch wiring; data tests catch the world changing, and they keep running in production after deploy.")

"""Chapter 23 tests: the pure-Python checks used in the labs, plus a smoke run of the fast (non-Spark) labs.
The Spark labs carry their own asserts; run them with ./run_labs.sh."""
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]


def classify(old, new):
    added = {c: t for c, t in new.items() if c not in old}
    removed = {c: t for c, t in old.items() if c not in new}
    renames = [(r, a) for r, rt in removed.items() for a, at in added.items()
               if rt == at and SequenceMatcher(None, r, a).ratio() >= 0.5]
    return added, removed, renames


def test_rename_detected_and_unrelated_addition_not_flagged():
    old = {"order_id": "int", "amount": "double", "coupon": "string"}
    new = {"order_id": "int", "total_amount": "double", "tip": "double"}
    added, removed, renames = classify(old, new)
    assert renames == [("amount", "total_amount")]
    assert set(added) == {"total_amount", "tip"} and set(removed) == {"amount", "coupon"}


def test_dedup_keeps_first_ingested():
    rows = [(1, "b1", 1), (1, "b1-retry", 2), (2, "b1", 1)]
    best = {}
    for oid, batch, ts in sorted(rows, key=lambda r: (r[0], r[2], r[1])):
        best.setdefault(oid, batch)
    assert best == {1: "b1", 2: "b1"}


@pytest.mark.parametrize("lab,marker", [
    ("lab_09_reduce_cloud_cost", "plan saves about"),
    ("lab_10_full_vs_incremental", "deleted customers still present"),
    ("lab_12_wrong_dashboard_numbers", "gold now matches the source for every day"),
])
def test_fast_labs(lab, marker):
    r = subprocess.run([sys.executable, str(HERE / "labs" / f"{lab}.py")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert marker in r.stdout


@pytest.mark.spark
def test_rerun_lab_has_no_duplicates():
    r = subprocess.run([sys.executable, str(HERE / "labs" / "lab_01_rerun_after_partial_failure.py")],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.count("duplicate order_ids: 0") == 2

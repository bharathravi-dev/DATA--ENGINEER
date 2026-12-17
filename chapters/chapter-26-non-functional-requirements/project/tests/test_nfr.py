"""Checks for the Chapter 26 calculators and the mini project (a few seconds)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import nfr

STREAMS = {"orders": (2, 205), "rider_pings": (40, 180), "app_clicks": (25, 350)}


def test_daily_bytes_by_hand():
    assert nfr.daily_bytes(1_000, {"x": (2, 100)}) == 200_000


def test_storage_scales_linearly():
    a = nfr.lake_storage(nfr.daily_bytes(1_000_000, STREAMS), 7.3, 3)
    b = nfr.lake_storage(nfr.daily_bytes(10_000_000, STREAMS), 7.3, 3)
    assert abs(b / a - 10) < 1e-9


def test_partitions_consumer_bound():
    eps, mbs = nfr.peak_rates(10_000_000, STREAMS, 4)
    assert nfr.partitions_needed(eps, mbs, consumer_eps=2000, partition_mb_s=5) == 32
    assert nfr.partitions_needed(1, 0.001, 2000, 5) == 3                 # minimum


def test_error_budget_and_burn():
    assert abs(nfr.error_budget(0.99, 43_200) - 432) < 1e-9
    assert abs(nfr.burn_rate(144, 1000, 0.99) - 14.4) < 1e-9


def test_dr_worst_case():
    assert nfr.dr_worst_case({"interval_min": 60, "lag_min": 10, "restore_tb_per_hour": 2.0}, 6) == (70, 255)
    assert nfr.dr_worst_case({"interval_min": 0, "lag_min": 5, "restore_tb_per_hour": None}, 2) == (5, 80)


def test_bucket_lint():
    pols = json.loads((ROOT / "security/bucket_policies.json").read_text())
    assert nfr.lint_bucket_policy(pols["foodrun-lake-prod"]) == []
    assert "public access" in nfr.lint_bucket_policy(pols["foodrun-exports"])


def test_secret_scan():
    code = 'x = "AKIA' + 'ABCDEFGHIJKLMNOP"\ny = os.environ["TOKEN"]\n'
    assert nfr.scan_secrets(code) == [(1, "aws_key")]


def test_breakeven():
    assert abs(nfr.serverless_breakeven_hours(1.0, 2.0) - 12) < 1e-9


def test_mini_project_runs_and_finds_known_failures():
    out = subprocess.run([sys.executable, str(ROOT / "mini_project.py")], capture_output=True, text=True, check=True).stdout
    assert "7 of 13 pass" in out
    assert "FAIL capacity    Kafka partitions" in out

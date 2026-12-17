"""Chapter 22 tests: sizing arithmetic, the design reviewer, and every lab's built-in correctness assertions."""
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from design_review import review  # noqa: E402
from sizing import Workload, human_bytes, spark_cores_needed  # noqa: E402


def test_billion_events_arithmetic():
    w = Workload("b", 1e9, 1_000, peak_factor=3, compression=8, retention_days=365)
    assert round(w.avg_eps) == 11_574 and round(w.peak_eps) == 34_722
    assert w.raw_per_day == 1e12 and w.stored_per_day == 125e9
    assert human_bytes(w.stored_total()) == "45.6 TB"


def test_partitions_and_cores_round_up():
    w = Workload("k", 1e9, 1_000, peak_factor=3)
    assert w.kafka_partitions(5) == 7                         # 34.7 MB/s / 5 -> 6.9 -> 7
    assert spark_cores_needed(1e12, mb_s_per_core=15, minutes=60) == 19


def test_reviewer_flags_a_thin_design():
    thin = "We use Kafka and Spark and put it in a data lake. It will be fast."
    res = review(thin)
    assert not any(res.values())


def test_reviewer_passes_the_sample_design():
    assert all(review((HERE / "designs" / "foodrun_platform.md").read_text()).values())


@pytest.mark.parametrize("lab,marker", [
    ("lab_02_batch_billion_events", "same counts after rerun: True"),
    ("lab_03_realtime_clickstream", "nightly batch recompute from the raw event log (Bronze): error 0"),
    ("lab_04_cdc_into_lakehouse", "MERGE by LSN with tombstones: 0 rows differ"),
    ("lab_05_ecommerce_warehouse", "Row counts equal"),
    ("lab_07_hadoop_migration", "partitions that still differ: 0"),
])
def test_lab_correctness(lab, marker):
    r = subprocess.run([sys.executable, str(HERE / "labs" / f"{lab}.py")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert marker in r.stdout

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("engine", ["pandas", "polars", "duckdb"])
def test_engines_agree_on_small_data(engine, tmp_path):
    from common.data import write
    from engines.bench import checksum, run_duckdb
    path = str(write(200_000, tmp_path / "o.parquet"))
    ref = run_duckdb(path)
    import engines.bench as b
    q1, q2 = getattr(b, f"run_{engine}")(path)
    assert checksum(q1) == checksum(ref[0]) and checksum(q2) == checksum(ref[1])
    assert len(q1) == 150 and len(q2) == 15


def test_peak_rss_is_this_process_not_the_parent():
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, '.'); from engines.bench import peak_rss_mb; "
                          "print(peak_rss_mb())"], cwd=ROOT, capture_output=True, text=True, check=True)
    assert float(out.stdout) < 500


def test_arrow_to_pandas_with_arrow_dtypes_is_cheap():
    from engines.arrow_interop import main
    res = dict(main(1_000_000))
    assert res["Arrow -> pandas (Arrow-backed dtypes)"] < res["the old way: read CSV back"]

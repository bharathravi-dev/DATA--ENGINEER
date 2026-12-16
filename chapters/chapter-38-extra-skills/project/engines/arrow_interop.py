"""Apache Arrow as the common memory format: move 5M rows between Polars, DuckDB and pandas
without serialising, and compare with the old way (write CSV, read CSV).

    python engines/arrow_interop.py
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import duckdb
import pandas as pd
import polars as pl
import pyarrow as pa

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from common.data import write  # noqa: E402


def timed(label: str, fn, results: list):
    t = time.perf_counter()
    out = fn()
    results.append((label, time.perf_counter() - t))
    return out


def main(rows: int = 5_000_000) -> list[tuple[str, float]]:
    path = write(rows)
    res: list[tuple[str, float]] = []
    df = timed("read Parquet into Polars", lambda: pl.read_parquet(path), res)
    # DuckDB scans the Polars frame through Arrow, without copying it in. register() names it explicitly;
    # a bare `FROM df` also works when df is a local variable of the calling function (a "replacement scan").
    con = duckdb.connect()
    con.register("orders", df)
    agg = timed("DuckDB SQL over the Polars frame (no copy in)", lambda: con.sql(
        "SELECT city, COUNT(*) n, SUM(amount) revenue FROM orders GROUP BY city ORDER BY city").pl(), res)
    tbl = timed("Polars -> Arrow table", lambda: df.to_arrow(), res)
    timed("Arrow -> pandas (Arrow-backed dtypes)", lambda: tbl.to_pandas(types_mapper=pd.ArrowDtype), res)
    timed("Arrow -> pandas (NumPy dtypes, copies)", lambda: tbl.to_pandas(), res)
    with tempfile.TemporaryDirectory() as d:
        csv = Path(d) / "x.csv"
        timed("the old way: write CSV", lambda: df.write_csv(csv), res)
        timed("the old way: read CSV back", lambda: pl.read_csv(csv, try_parse_dates=True), res)
    assert agg.height == 5 and isinstance(tbl, pa.Table)
    for label, s in res:
        print(f"{label:<48} {s * 1000:8.1f} ms")
    return res


if __name__ == "__main__":
    main()

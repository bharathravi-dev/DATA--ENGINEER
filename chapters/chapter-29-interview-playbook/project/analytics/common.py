"""Load the FoodRun CSVs into DuckDB and pandas, and compare two result frames."""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data" / "out"
TABLES = ["users", "events", "orders", "assignments", "restaurants"]


def ensure_data() -> None:
    if not (DATA / "events.csv").exists():
        import sys
        sys.path.insert(0, str(DATA.parent))
        from make_data import build, write  # type: ignore
        write(build())


def connect() -> duckdb.DuckDBPyConnection:
    ensure_data()
    con = duckdb.connect()
    for t in TABLES:
        con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{DATA / (t + '.csv')}')")
    return con


def frames() -> dict[str, pd.DataFrame]:
    ensure_data()
    parse = {"users": ["signup_date"], "events": ["event_time"], "orders": ["order_time"]}
    return {t: pd.read_csv(DATA / f"{t}.csv", parse_dates=parse.get(t, False)) for t in TABLES}


def same(a: pd.DataFrame, b: pd.DataFrame, decimals: int = 4) -> bool:
    """True if two frames hold the same rows (column order and row order ignored)."""
    if sorted(a.columns) != sorted(b.columns):
        raise AssertionError(f"columns differ: {list(a.columns)} vs {list(b.columns)}")
    cols = sorted(a.columns)

    def norm(df: pd.DataFrame) -> pd.DataFrame:
        df = df[cols].copy()
        for c in cols:
            if df[c].dtype == object and len(df) and all(
                    hasattr(v, "year") for v in df[c].dropna().head(20)):
                df[c] = pd.to_datetime(df[c])
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                df[c] = df[c].dt.strftime("%Y-%m-%d %H:%M:%S")
            elif pd.api.types.is_numeric_dtype(df[c]):
                df[c] = df[c].astype(float).round(decimals)
            else:
                df[c] = df[c].astype(str)
        return df.sort_values(cols).reset_index(drop=True)

    na, nb = norm(a), norm(b)
    return na.shape == nb.shape and na.equals(nb)

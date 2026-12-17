"""Prove the five clouds' SQL computes the same answer, without any cloud account.

For each platform file, every statement under a `-- @check <table>` marker is:
  1. cut down to its SELECT (the CREATE ... WITH(...) / DYNAMIC TABLE / MATERIALIZED VIEW
     wrapper is platform-only syntax),
  2. table names are mapped to the local names (foodrun_raw.x -> raw.x, silver_orders -> silver.orders),
  3. transpiled from the platform dialect to DuckDB with sqlglot,
  4. run on the generated FoodRun data, and the result compared with common/reference.py.

A match means the logic is right. It does NOT prove the DDL, permissions, file formats or
cloud wiring are right: that is what the real run in each lesson is for.

Usage: python tools/check_sql.py [--platform athena|bigquery|fabric|databricks|snowflake]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
import sqlglot

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from common.reference import build_reference, connect, fetch  # noqa: E402

PLATFORMS = {
    # name: (file, sqlglot dialect, name map)
    "athena": ("aws/athena/02_silver_gold.sql", "athena",
               {"foodrun_raw.": "raw.", "foodrun_silver.": "silver.", "foodrun_gold.": "gold."}),
    "bigquery": ("gcp/bigquery/02_silver_gold.sql", "bigquery",
                 {"foodrun_raw.": "raw.", "foodrun_silver.": "silver.", "foodrun_gold.": "gold."}),
    "fabric": ("azure/fabric/02_silver_gold.sql", "tsql", {}),
    "databricks": ("databricks/src/foodrun_pipeline.sql", "databricks",
                   {"bronze_order_events": "raw.order_events", "bronze_restaurants": "raw.restaurants",
                    "silver_orders": "silver.orders"}),
    "snowflake": ("snowflake/02_silver_gold.sql", "snowflake", {}),
}

CHECK = re.compile(r"--\s*@check\s+(\S+)\s*\n(.*?;)\s*$", re.S | re.M)
BODY = re.compile(r"\bAS\s*\n?\s*(WITH|SELECT)\b", re.I)


def blocks(text: str) -> list[tuple[str, str]]:
    """(target table, SELECT body) for every @check block, in file order."""
    out = []
    for target, stmt in CHECK.findall(text):
        # strip line comments so a ';' or 'AS SELECT' inside a comment cannot confuse us
        stmt = re.sub(r"--[^\n]*", "", stmt).strip().rstrip(";")
        m = BODY.search(stmt)
        if not m:
            raise ValueError(f"no 'AS SELECT' found for {target}")
        out.append((target, stmt[m.start(1):]))
    return out


def to_duckdb(select: str, dialect: str, names: dict) -> str:
    for a, b in names.items():
        select = re.sub(rf"\b{re.escape(a)}" if a[-1] != "." else re.escape(a), b, select)
    return sqlglot.transpile(select, read=dialect, write="duckdb", pretty=True)[0]


def compare(got: pd.DataFrame, want: pd.DataFrame) -> list[str]:
    problems = []
    if list(got.columns) != list(want.columns):
        problems.append(f"columns {list(got.columns)} != {list(want.columns)}")
        return problems
    if len(got) != len(want):
        problems.append(f"{len(got)} rows, expected {len(want)}")
        return problems
    for c in want.columns:
        g, w = got[c], want[c]
        if pd.api.types.is_numeric_dtype(w) or str(w.dtype) == "object" and isinstance(w.iloc[0], float):
            diff = (pd.to_numeric(g, errors="coerce").astype(float) - pd.to_numeric(w, errors="coerce").astype(float)).abs()
            if (diff.fillna(0) > 0.011).any() or (g.isna() != w.isna()).any():
                problems.append(f"column {c}: max diff {diff.max():.4f}")
        else:
            # both-missing counts as equal (pandas 3 keeps NaN in astype(str), and NaN != NaN)
            both_na = g.isna().values & w.isna().values
            bad = ((g.astype(str).values != w.astype(str).values) & ~both_na).sum()
            if bad:
                problems.append(f"column {c}: {bad} values differ")
    return problems


def check(platform: str, ref: dict | None = None, verbose: bool = False, file: str | None = None) -> dict:
    default_file, dialect, names = PLATFORMS[platform]
    text = (ROOT / (file or default_file)).read_text()
    con = connect()
    ref = ref or build_reference(connect())
    results = {}
    for target, select in blocks(text):
        sql = to_duckdb(select, dialect, names)
        if verbose:
            print(f"--- {platform} {target} as DuckDB:\n{sql}\n")
        con.execute(f"CREATE OR REPLACE TABLE {target} AS {sql}")
        got = fetch(con, target)
        results[target] = compare(got, ref[target])
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", choices=list(PLATFORMS))
    ap.add_argument("--file", help="check another file written in --platform's dialect")
    ap.add_argument("--show-sql", action="store_true")
    a = ap.parse_args()
    ref = build_reference(connect())
    failed = 0
    print(f"{'platform':<11} {'table':<22} result")
    for p in [a.platform] if a.platform else PLATFORMS:
        for target, problems in check(p, ref, a.show_sql, a.file).items():
            print(f"{p:<11} {target:<22} {'MATCH' if not problems else 'DIFF: ' + '; '.join(problems)}")
            failed += bool(problems)
    print(f"\n{failed} mismatches" if failed else "\nall platforms match the reference")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

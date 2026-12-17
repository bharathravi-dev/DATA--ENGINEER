"""The platform's config-driven ingestion + transform engine (lesson 01: self-serve ingestion).

A team writes YAML and SQL; the platform owns this code, its tests, its monitoring and its upgrades.

ingest.yaml:
  source: {type: csv | sqlite | jsonl, path: ..., table: ... (sqlite), watermark: column (optional, incremental)}
  bronze: name of the Bronze table
transform.sql: a SELECT over {bronze} producing the Silver table
product.yaml: descriptor with output columns, keys and checks (Ch 25 lesson 03 style)
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd
import yaml
from deltalake import DeltaTable, write_deltalake


def load_yaml(p):
    return yaml.safe_load(Path(p).read_text())


def _read_source(src, base, since=None):
    path = (base / src["path"]).resolve() if "path" in src else None
    if src["type"] == "csv":
        return pd.read_csv(path)
    if src["type"] == "jsonl":
        return pd.DataFrame([json.loads(l) for l in path.read_text().splitlines() if l.strip()])
    if src["type"] == "sqlite":
        q = f"SELECT * FROM {src['table']}"
        params = ()
        if src.get("watermark") and since is not None:
            q += f" WHERE {src['watermark']} > ?"
            params = (since.item() if hasattr(since, "item") else since,)
        with sqlite3.connect(path) as c:
            return pd.read_sql_query(q, c, params=params)
    raise ValueError(f"unsupported source type {src['type']}")


def ingest(product_dir, lake):
    """Source -> Bronze Delta table, append-only, with lineage columns. Incremental if a watermark is set."""
    product_dir, lake = Path(product_dir), Path(lake)
    cfg = load_yaml(product_dir / "ingest.yaml")
    src = cfg["source"]
    table = lake / "bronze" / cfg["bronze"]
    since = None
    if src.get("watermark") and table.exists():
        since = read_delta(table)[src["watermark"]].max()
    df = _read_source(src, product_dir, since)
    if df.empty:
        return 0
    df["_batch_id"] = str(uuid.uuid4())[:8]
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    df["_source"] = f"{src['type']}:{src.get('table') or src.get('path')}"
    write_deltalake(str(table), df, mode="append", schema_mode="merge")
    return len(df)


def read_delta(table):
    return DeltaTable(str(table)).to_pyarrow_dataset().to_table().to_pandas()


def transform(product_dir, lake):
    """Bronze -> Silver with the team's SQL; the platform handles reading, writing and overwrite semantics."""
    product_dir, lake = Path(product_dir), Path(lake)
    cfg = load_yaml(product_dir / "ingest.yaml")
    desc = load_yaml(product_dir / "product.yaml")
    bronze = read_delta(lake / "bronze" / cfg["bronze"])
    con = duckdb.connect()
    con.register("bronze", bronze)
    sql = (product_dir / "transform.sql").read_text().replace("{bronze}", "bronze")
    out = con.execute(sql).df()
    target = lake / "silver" / f"{desc['domain']}_{desc['name']}"
    write_deltalake(str(target), out, mode="overwrite", schema_mode="overwrite")
    return out


def check(product_dir, lake):
    """Run the descriptor's data checks on Silver. Returns a list of failures."""
    product_dir, lake = Path(product_dir), Path(lake)
    desc = load_yaml(product_dir / "product.yaml")
    df = read_delta(lake / "silver" / f"{desc['domain']}_{desc['name']}")
    fails = []
    declared = [c["name"] for c in desc["output_port"]["columns"]]
    if list(df.columns) != declared:
        fails.append(f"columns {list(df.columns)} != declared {declared}")
    for k in desc.get("checks", {}).get("unique", []):
        if df[k].duplicated().any():
            fails.append(f"{k} not unique ({int(df[k].duplicated().sum())} duplicates)")
    for k in desc.get("checks", {}).get("not_null", []):
        if df[k].isna().any():
            fails.append(f"{k} has {int(df[k].isna().sum())} nulls")
    mn = desc.get("checks", {}).get("min_rows", 1)
    if len(df) < mn:
        fails.append(f"{len(df)} rows < min_rows {mn}")
    return fails


def run(product_dir, lake):
    n = ingest(product_dir, lake)
    out = transform(product_dir, lake)
    return dict(ingested=n, silver_rows=len(out), failures=check(product_dir, lake))

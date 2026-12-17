"""Data contracts as code (lesson 10).

  validate(df, contract, now)  -> list of violations for one batch (the consumer-side / pipeline check)
  diff(old, new)               -> list of (change, breaking?) between two contract versions
  gate(old, new)               -> (ok, messages): the producer's CI check; breaking changes need a MAJOR bump

Usage: python contract.py contracts/orders_v1.yaml contracts/orders_v1_1_proposed.yaml
"""
import sys
from pathlib import Path

import pandas as pd
import yaml

WIDENING = {("int", "float"), ("int", "bigint"), ("float", "double")}
DTYPE_OK = {
    "int": lambda s: pd.api.types.is_integer_dtype(s),
    "bigint": lambda s: pd.api.types.is_integer_dtype(s),
    "float": lambda s: pd.api.types.is_float_dtype(s) or pd.api.types.is_integer_dtype(s),
    "double": lambda s: pd.api.types.is_float_dtype(s),
    "string": lambda s: pd.api.types.is_string_dtype(s) or pd.api.types.is_object_dtype(s),
    "timestamp": lambda s: pd.api.types.is_datetime64_any_dtype(s),
}


def load(path):
    return yaml.safe_load(Path(path).read_text())


def validate(df, c, now=None):
    v = []
    cols = {f["name"]: f for f in c["schema"]}
    missing = [n for n in cols if n not in df.columns]
    extra = [n for n in df.columns if n not in cols]
    if missing:
        v.append(f"missing columns {missing}")
    if extra:
        v.append(f"undeclared columns {extra} (add them to the contract first)")
    for n, f in cols.items():
        if n not in df.columns:
            continue
        s = df[n]
        if not DTYPE_OK[f["type"]](s):
            v.append(f"{n}: type {s.dtype} is not {f['type']}")
            continue
        if f.get("required") and s.isna().any():
            v.append(f"{n}: {int(s.isna().sum())} nulls in a required column")
        if f.get("unique") and s.duplicated().any():
            v.append(f"{n}: {int(s.duplicated().sum())} duplicate values")
        if "enum" in f:
            bad = sorted(set(s.dropna()) - set(f["enum"]))
            if bad:
                v.append(f"{n}: values not in contract {bad}")
        if "min" in f and (s < f["min"]).any():
            v.append(f"{n}: {int((s < f['min']).sum())} values below {f['min']}")
        if "max" in f and (s > f["max"]).any():
            v.append(f"{n}: {int((s > f['max']).sum())} values above {f['max']} (unit change?)")
    fresh = c.get("quality", {}).get("freshness_minutes")
    if fresh and now is not None and "event_time" in df.columns and len(df):
        lag = (now - df["event_time"].max()).total_seconds() / 60
        if lag > fresh:
            v.append(f"stale: newest event is {lag:.0f} min old, contract says {fresh}")
    return v


def diff(old, new):
    o = {f["name"]: f for f in old["schema"]}
    n = {f["name"]: f for f in new["schema"]}
    ch = []
    for name in o.keys() - n.keys():
        ch.append((f"column '{name}' removed (or renamed)", True))
    for name in n.keys() - o.keys():
        req = n[name].get("required")
        ch.append((f"column '{name}' added ({'required' if req else 'optional'})", False))
    for name in o.keys() & n.keys():
        a, b = o[name], n[name]
        if a["type"] != b["type"]:
            ch.append((f"'{name}' type {a['type']} -> {b['type']}", (a["type"], b["type"]) not in WIDENING))
        if a.get("required") and not b.get("required"):
            ch.append((f"'{name}' may now be null", True))
        if not a.get("required") and b.get("required"):
            ch.append((f"'{name}' is now always present", False))
        ea, eb = set(a.get("enum", [])), set(b.get("enum", []))
        if eb - ea and ea:
            ch.append((f"'{name}' new values {sorted(eb - ea)} (consumers' CASE/IF logic must handle them)", True))
        if ea - eb and eb:
            ch.append((f"'{name}' values no longer sent {sorted(ea - eb)}", False))
        if b.get("max", float("inf")) > a.get("max", float("inf")) or b.get("min", float("-inf")) < a.get("min", float("-inf")):
            ch.append((f"'{name}' allowed range widened", True))
    return sorted(ch)


def _ver(s):
    return tuple(int(x) for x in str(s).split("."))


def gate(old, new):
    changes = diff(old, new)
    vo, vn = _ver(old["version"]), _ver(new["version"])
    msgs = [f"{'BREAKING ' if b else 'compatible'} {c}" for c, b in changes]
    breaking = any(b for _, b in changes)
    if breaking and vn[0] <= vo[0]:
        msgs.append(f"FAIL: breaking changes need a major version bump ({old['version']} -> {vo[0] + 1}.0.0)")
        return False, msgs
    if changes and vn <= vo:
        msgs.append("FAIL: changes need a version bump")
        return False, msgs
    if breaking:
        msgs.append(f"PASS as a new major version {new['version']}: publish it alongside "
                    f"v{vo[0]} and tell consumers {old.get('consumers')}")
    else:
        msgs.append("PASS")
    return True, msgs


if __name__ == "__main__":
    ok, msgs = gate(load(sys.argv[1]), load(sys.argv[2]))
    print("\n".join(msgs))
    sys.exit(0 if ok else 1)

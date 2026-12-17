"""A minimal semantic (metrics) layer: compile metric requests into SQL from semantic/metrics.yaml (lesson 09).

    sql = compile_query(["net_revenue", "average_order_value"], ["city"], where="day = DATE '2026-03-01'")

Real tools (dbt Semantic Layer / MetricFlow, Cube, LookML, Databricks metric views) do the same idea with
far more features: time grains, caching, access control, APIs for BI tools.
"""
import re
from pathlib import Path

import yaml

SPEC = Path(__file__).resolve().parent / "semantic" / "metrics.yaml"


def load(path=SPEC):
    return yaml.safe_load(Path(path).read_text())


def _expand(expr, measures):
    # replace measure names with their SQL, longest names first so 'refunds' doesn't eat 'refunds_x'
    for name in sorted(measures, key=len, reverse=True):
        expr = re.sub(rf"\b{name}\b", f"({measures[name]['sql']})", expr)
    return expr


def compile_query(metrics, dims=(), where=None, spec=None, order=True, round_to=2):
    s = spec or load()
    unknown = [m for m in metrics if m not in s["metrics"]] + [d for d in dims if d not in s["dimensions"]]
    if unknown:
        raise KeyError(f"not defined in the semantic layer: {unknown}")
    joins = []
    for d in dims:
        j = s["dimensions"][d].get("join")
        if j and s["joins"][j] not in joins:
            joins.append(s["joins"][j])
    where_sql = [s["source"]["always_filter"]]
    if where:
        # allow filters on dimension names: "city = 'Pune'" -> "o.city = 'Pune'"
        w = where
        for d in sorted(s["dimensions"], key=len, reverse=True):
            w = re.sub(rf"\b{d}\b", s["dimensions"][d]["sql"], w)
            if s["dimensions"][d].get("join") and s["dimensions"][d]["sql"] in w and \
                    s["joins"][s["dimensions"][d]["join"]] not in joins:
                joins.append(s["joins"][s["dimensions"][d]["join"]])
        where_sql.append(w)
    select = [f"{s['dimensions'][d]['sql']} AS {d}" for d in dims]
    for m in metrics:
        e = _expand(s["metrics"][m]["expr"], s["measures"])
        select.append(f"ROUND({e}, {round_to}) AS {m}" if round_to is not None else f"{e} AS {m}")
    sql = f"SELECT {', '.join(select)}\nFROM {s['source']['table']} {s['source']['alias']}"
    if joins:
        sql += "\n" + "\n".join(joins)
    sql += "\nWHERE " + " AND ".join(f"({w})" for w in where_sql)
    if dims:
        sql += "\nGROUP BY " + ", ".join(str(i + 1) for i in range(len(dims)))
        if order:
            sql += "\nORDER BY " + ", ".join(str(i + 1) for i in range(len(dims)))
    return sql

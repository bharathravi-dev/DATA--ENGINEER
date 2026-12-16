"""A tiny semantic layer: compile metric requests from metrics.yml into SQL.

    from semantic import Layer
    layer = Layer()
    sql = layer.compile(["net_revenue", "aov"], by=["week", "city"], filters={"city": "Pune"})
    df = layer.query(["net_revenue"], by=["month"])

It does what dbt MetricFlow, Cube, LookML, Unity Catalog metric views and Power BI
semantic models do at their core: one definition per metric, many queries.
Ratio metrics are computed from their parts *after* aggregation, never by
averaging ratios. Metrics from different entities are queried separately and
joined on the requested dimensions.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
AGG = {"sum": "SUM({e})", "count": "COUNT(*)", "count_distinct": "COUNT(DISTINCT {e})",
       "avg": "AVG({e})", "max": "MAX({e})", "min": "MIN({e})"}


class MetricError(ValueError):
    pass


def _lit(v) -> str:
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


@dataclass
class Layer:
    spec_path: Path = HERE / "metrics.yml"

    def __post_init__(self):
        self.spec = yaml.safe_load(self.spec_path.read_text())
        self.metrics = self.spec["metrics"]
        self.dims = self.spec["dimensions"]
        self.entities = self.spec["entities"]

    # -------------------------------------------------------------- helpers
    def base_metrics(self, names: list[str]) -> list[str]:
        out: list[str] = []
        for n in names:
            if n not in self.metrics:
                raise MetricError(f"unknown metric: {n}")
            m = self.metrics[n]
            parts = m["ratio"] if "ratio" in m else [n]
            for p in parts:
                if p not in out:
                    out.append(p)
        return out

    def _agg_sql(self, name: str) -> str:
        m = self.metrics[name]
        agg = AGG[m["agg"]].format(e=m.get("expr", "*"))
        if m.get("filter"):
            agg += f" FILTER (WHERE {m['filter']})"
        if m["agg"] == "sum":
            agg = f"COALESCE({agg}, 0)"    # no matching rows means 0 revenue, not NULL
        return f"{agg} AS {name}"

    def _entity_sql(self, entity: str, metrics: list[str], by: list[str], filters: dict | None) -> str:
        ent = self.entities[entity]
        joins, cols = [], []
        for d in by:
            if d not in self.dims:
                raise MetricError(f"unknown dimension: {d}")
            dim = self.dims[d]
            if "entities" in dim and entity not in dim["entities"]:
                raise MetricError(f"dimension {d} is not available for {entity} metrics")
            if dim.get("join") and ent["joins"][dim["join"]] not in joins:
                joins.append(ent["joins"][dim["join"]])
            cols.append(f"{dim['expr']} AS {d}")
        conds = []
        for d, val in (filters or {}).items():
            if d not in self.dims:
                raise MetricError(f"unknown dimension in filter: {d}")
            dim = self.dims[d]
            if "entities" in dim and entity not in dim["entities"]:
                raise MetricError(f"filter {d} is not available for {entity} metrics")
            if dim.get("join") and ent["joins"][dim["join"]] not in joins:
                joins.append(ent["joins"][dim["join"]])
            vals = val if isinstance(val, (list, tuple)) else [val]
            conds.append(f"{dim['expr']} IN ({', '.join(_lit(v) for v in vals)})")
        sel = cols + [self._agg_sql(m) for m in metrics]
        sql = f"SELECT {', '.join(sel)}\nFROM {ent['table']} " + " ".join(joins)
        if conds:
            sql += "\nWHERE " + " AND ".join(conds)
        if by:
            sql += "\nGROUP BY " + ", ".join(str(i) for i in range(1, len(by) + 1))
        return sql

    # -------------------------------------------------------------- public
    def compile(self, metrics: list[str], by: list[str] | None = None, filters: dict | None = None) -> str:
        by = by or []
        base = self.base_metrics(metrics)
        groups: dict[str, list[str]] = {}
        for b in base:
            groups.setdefault(self.metrics[b]["entity"], []).append(b)
        ctes = [f"e{i} AS (\n{self._entity_sql(ent, ms, by, filters)})" for i, (ent, ms) in enumerate(groups.items())]
        select = list(by)
        for m in metrics:
            spec = self.metrics[m]
            if "ratio" in spec:
                num, den = spec["ratio"]
                select.append(f"ROUND(CAST({num} AS DOUBLE) / NULLIF({den}, 0), 4) AS {m}")
            else:
                select.append(m)
        frm = "e0"
        for i in range(1, len(groups)):
            frm += f" FULL JOIN e{i} USING ({', '.join(by)})" if by else f" CROSS JOIN e{i}"
        sql = "WITH " + ",\n".join(ctes) + f"\nSELECT {', '.join(select)}\nFROM {frm}"
        if by:
            sql += "\nORDER BY " + ", ".join(by)
        return sql

    def query(self, metrics: list[str], by: list[str] | None = None, filters: dict | None = None, con=None) -> pd.DataFrame:
        if con is None:
            import sys
            sys.path.insert(0, str(HERE.parent / "gold"))
            from build_gold import connect  # type: ignore
            con = connect()
        return con.execute(self.compile(metrics, by, filters)).df()

    def describe(self) -> str:
        rows = [f"| `{k}` | {('ratio of ' + ' / '.join(v['ratio'])) if 'ratio' in v else v['agg']} | {v.get('description', '')} |"
                for k, v in self.metrics.items()]
        return "| Metric | Type | Definition |\n|---|---|---|\n" + "\n".join(rows)

"""A tiny semantic layer: governed metric and dimension definitions, compiled to SQL.

Agents ask for {metric, dimensions, filters}; they never write joins or business logic.
"""
from __future__ import annotations

import yaml

LAYER_YAML = """
model: foodrun_orders
base: orders o
joins:
  restaurants: JOIN restaurants r ON r.restaurant_id = o.restaurant_id
  cities: JOIN cities c ON c.city = r.city
metrics:
  orders:        {sql: "count(*)", description: "All orders placed, any status"}
  delivered_orders: {sql: "count(*) FILTER (WHERE o.status = 'delivered')", description: "Orders delivered"}
  gmv:
    sql: "round(sum(o.amount) FILTER (WHERE o.status = 'delivered'), 2)"
    description: "Gross merchandise value in INR, delivered orders only"
  aov:
    sql: "round(avg(o.amount) FILTER (WHERE o.status = 'delivered'), 2)"
    description: "Average order value in INR, delivered orders only"
  late_rate:
    sql: "round(avg((o.delivery_minutes > 45)::INT) FILTER (WHERE o.status = 'delivered'), 4)"
    description: "Share of delivered orders that took more than 45 minutes"
  cancel_rate:   {sql: "round(avg((o.status = 'cancelled')::INT), 4)", description: "Share of orders cancelled"}
dimensions:
  city:       {sql: "r.city", needs: [restaurants]}
  region:     {sql: "c.region", needs: [restaurants, cities]}
  cuisine:    {sql: "r.cuisine", needs: [restaurants]}
  restaurant: {sql: "r.name", needs: [restaurants]}
  order_date: {sql: "CAST(o.ordered_at AS DATE)", needs: []}
  hour:       {sql: "hour(o.ordered_at)", needs: []}
  status:     {sql: "o.status", needs: []}
"""

LAYER = yaml.safe_load(LAYER_YAML)


class SemanticError(ValueError):
    pass


def _lit(v):
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def compile_query(req: dict, layer: dict = LAYER) -> str:
    """req = {"metrics": [...], "dimensions": [...], "filters": [{"dimension","op","value"}],
              "order_by": "metric_or_dim", "desc": bool, "limit": int}"""
    metrics, dims = req.get("metrics", []), req.get("dimensions", [])
    if not metrics:
        raise SemanticError("ask for at least one metric")
    for m in metrics:
        if m not in layer["metrics"]:
            raise SemanticError(f"unknown metric '{m}'. Known: {sorted(layer['metrics'])}")
    filters = req.get("filters", [])
    used = dims + [f["dimension"] for f in filters]
    for d in used:
        if d not in layer["dimensions"]:
            raise SemanticError(f"unknown dimension '{d}'. Known: {sorted(layer['dimensions'])}")
    needs = []
    for d in used:
        for j in layer["dimensions"][d]["needs"]:
            if j not in needs:
                needs.append(j)
    select = [f"{layer['dimensions'][d]['sql']} AS {d}" for d in dims]
    select += [f"{layer['metrics'][m]['sql']} AS {m}" for m in metrics]
    sql = f"SELECT {', '.join(select)} FROM {layer['base']}"
    for j in ["restaurants", "cities"]:
        if j in needs:
            sql += " " + layer["joins"][j]
    where = []
    for f in filters:
        col, op, v = layer["dimensions"][f["dimension"]]["sql"], f.get("op", "="), f["value"]
        if op not in {"=", "!=", ">", ">=", "<", "<=", "in", "between"}:
            raise SemanticError(f"operator '{op}' not allowed")
        if op == "in":
            where.append(f"{col} IN ({', '.join(_lit(x) for x in v)})")
        elif op == "between":
            where.append(f"{col} BETWEEN {_lit(v[0])} AND {_lit(v[1])}")
        else:
            where.append(f"{col} {op} {_lit(v)}")
    if where:
        sql += " WHERE " + " AND ".join(where)
    if dims:
        sql += " GROUP BY " + ", ".join(str(i + 1) for i in range(len(dims)))
    if req.get("order_by"):
        if req["order_by"] not in metrics + dims:
            raise SemanticError("order_by must be a requested metric or dimension")
        sql += f" ORDER BY {req['order_by']}{' DESC' if req.get('desc') else ''}"
    sql += f" LIMIT {min(int(req.get('limit', 100)), 1000)}"
    return sql


def catalog(layer: dict = LAYER) -> dict:
    return {"metrics": {k: v["description"] for k, v in layer["metrics"].items()},
            "dimensions": sorted(layer["dimensions"])}

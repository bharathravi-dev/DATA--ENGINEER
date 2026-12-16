"""FoodRun MCP server: governed, read-only access to the gold layer for AI agents.

Run over stdio:   python foodrun_mcp.py
Tools return data from DuckDB through the semantic layer or the SQL guard; every call is audited.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from common import connect, load_reviews, make_reviews  # noqa: E402
from foodrun_db import DESCRIPTIONS, PII_COLUMNS, SCHEMA, build_warehouse  # noqa: E402
from redact import redact  # noqa: E402
from semantic import SemanticError, catalog, compile_query  # noqa: E402
from sql_guard import GuardError, guard  # noqa: E402

MAX_ROWS = 200


def create_server(con=None) -> tuple[MCPServer, object]:
    if con is None:
        con = connect()
        build_warehouse(con)
        load_reviews(con, make_reviews(2000))
    con.execute("CREATE TABLE IF NOT EXISTS mcp_audit (ts TIMESTAMP DEFAULT now(), tool VARCHAR, args VARCHAR, "
                "status VARCHAR, rows INT, ms DOUBLE)")
    server = MCPServer("foodrun-data", instructions=(
        "Read-only FoodRun analytics. Prefer query_metrics (governed definitions) over run_readonly_sql. "
        "Amounts are INR. PII is never returned."))

    def audit(tool, args, status, rows, t0):
        con.execute("INSERT INTO mcp_audit (tool, args, status, rows, ms) VALUES (?,?,?,?,?)",
                    [tool, json.dumps(args, default=str), status, rows, (time.perf_counter() - t0) * 1000])

    def rows_of(sql):
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchmany(MAX_ROWS)]

    @server.tool()
    def list_metrics() -> dict:
        """List governed metrics (with definitions) and dimensions you can group or filter by."""
        t0 = time.perf_counter()
        out = catalog()
        audit("list_metrics", {}, "ok", len(out["metrics"]), t0)
        return out

    @server.tool()
    def describe_table(name: str) -> dict:
        """Describe a gold-layer table: purpose and columns. PII columns are hidden."""
        t0 = time.perf_counter()
        if name not in SCHEMA:
            audit("describe_table", {"name": name}, "error", 0, t0)
            raise ToolError(f"unknown table '{name}'. Tables: {sorted(SCHEMA)}")
        cols = {c: t for c, t in SCHEMA[name].items() if (name, c) not in PII_COLUMNS}
        audit("describe_table", {"name": name}, "ok", len(cols), t0)
        return {"table": name, "description": DESCRIPTIONS[name], "columns": cols}

    @server.tool()
    def query_metrics(metrics: list[str], dimensions: list[str] | None = None, filters: list[dict] | None = None,
                      order_by: str | None = None, desc: bool = False, limit: int = 50) -> dict:
        """Answer a business question with governed metrics. filters: [{"dimension","op","value"}],
        op one of = != > >= < <= in between. Example: metrics=["gmv"], dimensions=["city"]."""
        t0 = time.perf_counter()
        req = {"metrics": metrics, "dimensions": dimensions or [], "filters": filters or [], "order_by": order_by,
               "desc": desc, "limit": min(limit, MAX_ROWS)}
        try:
            sql = compile_query(req)
        except SemanticError as e:
            audit("query_metrics", req, "refused", 0, t0)
            raise ToolError(str(e)) from e
        rows = rows_of(sql)
        audit("query_metrics", req, "ok", len(rows), t0)
        return {"sql": sql, "rows": rows}

    @server.tool()
    def run_readonly_sql(sql: str) -> dict:
        """Run one read-only SELECT on the gold layer (orders, restaurants, customers, cities).
        Writes, unknown tables and PII columns are rejected. At most 200 rows."""
        t0 = time.perf_counter()
        try:
            safe = guard(sql, max_rows=MAX_ROWS)
        except GuardError as e:
            audit("run_readonly_sql", {"sql": sql}, "blocked", 0, t0)
            raise ToolError(f"blocked: {e}") from e
        rows = rows_of(safe)
        audit("run_readonly_sql", {"sql": sql}, "ok", len(rows), t0)
        return {"sql": safe, "rows": rows}

    @server.tool()
    def search_reviews(keyword: str, city: str | None = None, limit: int = 5) -> list[dict]:
        """Find recent customer reviews containing a keyword. Text is PII-redacted."""
        t0 = time.perf_counter()
        sql = "SELECT review_id, city, rating, text FROM raw_reviews WHERE text ILIKE ? "
        params = [f"%{keyword}%"]
        if city:
            sql += "AND city = ? "
            params.append(city)
        sql += "ORDER BY created_at DESC LIMIT ?"
        params.append(min(limit, 20))
        rows = [dict(review_id=r[0], city=r[1], rating=r[2], text=redact(r[3])[0])
                for r in con.execute(sql, params).fetchall()]
        audit("search_reviews", {"keyword": keyword, "city": city}, "ok", len(rows), t0)
        return rows

    @server.resource("foodrun://schema")
    def schema_resource() -> str:
        """Gold-layer tables and columns (PII hidden)."""
        return json.dumps({t: {"description": DESCRIPTIONS[t],
                               "columns": [c for c in cols if (t, c) not in PII_COLUMNS]}
                           for t, cols in SCHEMA.items()}, indent=1)

    @server.resource("foodrun://metrics")
    def metrics_resource() -> str:
        """Governed metric definitions."""
        return json.dumps(catalog(), indent=1)

    @server.prompt()
    def weekly_ops_review(city: str) -> str:
        """A starter prompt for a weekly operations review of one city."""
        return (f"Review last week's FoodRun operations for {city}. Use query_metrics for gmv, late_rate and "
                f"cancel_rate by order_date filtered to {city}, then search_reviews for 'late' in {city}. "
                "Report numbers with their metric names and say what you could not answer.")

    return server, con


if __name__ == "__main__":
    create_server()[0].run()            # stdio transport

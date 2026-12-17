"""Lab 06: talk to the FoodRun MCP server the way an AI agent would: in-process and over stdio."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mcp import Client, StdioServerParameters  # noqa: E402

from common import save, table  # noqa: E402
from foodrun_mcp import create_server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def text_of(result) -> str:
    return result.content[0].text if result.content else ""


def data_of(result):
    """Tool output as Python data: structured content if the server sent it, else the JSON text."""
    if result.structured_content is not None:
        return result.structured_content.get("result", result.structured_content)
    return json.loads(text_of(result))


async def in_process(out):
    server, con = create_server()
    async with Client(server) as c:
        tools = await c.list_tools()
        out.append("Tools the agent discovers:")
        for t in tools.tools:
            out.append(f"  - {t.name}({', '.join(t.input_schema.get('properties', {}))}): "
                       f"{(t.description or '').splitlines()[0]}")
        res = await c.list_resources()
        out.append("Resources: " + ", ".join(str(r.uri) for r in res.resources))
        prompts = await c.list_prompts()
        out.append("Prompts: " + ", ".join(p.name for p in prompts.prompts))

        out.append("\n1) query_metrics(gmv, late_rate by city, top 3 by gmv)")
        r = await c.call_tool("query_metrics", {"metrics": ["gmv", "late_rate"], "dimensions": ["city"],
                                                "order_by": "gmv", "desc": True, "limit": 3})
        out.append(table(data_of(r)["rows"]))

        out.append("\n2) run_readonly_sql: delivered orders per cuisine")
        r = await c.call_tool("run_readonly_sql", {"sql": "SELECT r.cuisine, count(*) AS n FROM orders o JOIN "
                                                   "restaurants r USING (restaurant_id) WHERE o.status='delivered' "
                                                   "GROUP BY 1 ORDER BY n DESC"})
        out.append("guarded SQL: " + data_of(r)["sql"])
        out.append(table(data_of(r)["rows"][:3]))

        out.append("\n3) search_reviews('call me') -> PII redacted")
        r = await c.call_tool("search_reviews", {"keyword": "call me", "limit": 2})
        for row in data_of(r):
            out.append(f"  {row['review_id']} {row['city']}: {row['text']}")

        out.append("\n4) Things the server refuses")
        for name, args in [("run_readonly_sql", {"sql": "SELECT email FROM customers"}),
                           ("run_readonly_sql", {"sql": "DROP TABLE orders"}),
                           ("query_metrics", {"metrics": ["profit"]}),
                           ("describe_table", {"name": "salaries"})]:
            r = await c.call_tool(name, args)
            out.append(f"  {name}{json.dumps(args)} -> is_error={r.is_error}: {text_of(r).replace('Error executing tool ', '')[:100]}")

        r = await c.read_resource("foodrun://schema")
        out.append("\n5) Resource foodrun://schema, customers columns: "
                   + str(json.loads(r.contents[0].text)["customers"]["columns"]))
        p = await c.get_prompt("weekly_ops_review", {"city": "Pune"})
        out.append("6) Prompt weekly_ops_review(Pune): " + p.messages[0].content.text[:95] + "...")

    out.append("\nAudit log (every tool call):")
    out.append(table(con.execute("SELECT tool, status, rows FROM mcp_audit ORDER BY ts").fetchall(),
                     ["tool", "status", "rows"]))


async def over_stdio(out):
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "foodrun_mcp.py")])
    async with Client(params) as c:
        r = await c.call_tool("query_metrics", {"metrics": ["orders", "cancel_rate"], "dimensions": ["region"],
                                                "order_by": "region"})
        out.append("\nSame server as a subprocess over stdio (how Claude Code / Claude Desktop launch it):")
        out.append(f"protocol version: {c.protocol_version}")
        out.append(table(data_of(r)["rows"]))


def main():
    out = []
    asyncio.run(in_process(out))
    asyncio.run(over_stdio(out))
    text = "\n".join(out)
    print(text)
    save("lab_06_mcp_server.txt", text)


if __name__ == "__main__":
    main()

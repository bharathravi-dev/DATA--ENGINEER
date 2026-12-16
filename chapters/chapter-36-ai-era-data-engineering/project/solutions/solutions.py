"""Code-checked solutions for Chapter 36 exercises 1-6."""
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import BaseModel, Field, ValidationError  # noqa: E402
from sqlglot import exp, parse_one  # noqa: E402

from common import PRICES, MockLLM, connect, cost_usd, make_reviews, save, table  # noqa: E402
from evals import gold_set, llm_labels  # noqa: E402
from gateway import Gateway, Provider, Team  # noqa: E402
from sql_guard import GuardError, guard  # noqa: E402

out = []


def ex1():
    """Monthly cost for 1M reviews: 141 input / 30 output tokens per call, 34% duplicates."""
    rows = []
    for m in PRICES:
        full = cost_usd(m, 141_000_000, 30_000_000)
        rows.append(dict(model=m, no_cache=round(full, 2), cache=round(full * 0.66, 2),
                         cache_batch=round(cost_usd(m, 141_000_000, 30_000_000, batch=True) * 0.66, 2)))
    out.append("Ex1 monthly USD for 1M reviews\n" + table(rows))
    return rows


class RefundClaim(BaseModel):
    order_id: str = Field(pattern=r"^FR-\d{6}$")
    amount_inr: float = Field(gt=0)
    reason: str


def repair_claim(raw: str) -> dict:
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    s = re.sub(r",\s*}", "}", s)                                    # trailing comma
    data = json.loads(s)
    if isinstance(data.get("amount_inr"), str):                     # "₹450" -> 450.0
        data["amount_inr"] = float(re.sub(r"[^\d.]", "", data["amount_inr"]))
    return data


def ex2():
    raws = ['{"order_id": "FR-123456", "amount_inr": 450, "reason": "cold food"}',
            '```json\n{"order_id": "FR-222222", "amount_inr": 120.5, "reason": "missing item"}\n```',
            '{"order_id": "FR-333333", "amount_inr": "₹380", "reason": "late",}',
            '{"order_id": "12345", "amount_inr": 200, "reason": "wrong item"}',
            '{"order_id": "FR-555555", "reason": "rude rider"}']
    res = []
    for r in raws:
        try:
            res.append(("ok", RefundClaim.model_validate(repair_claim(r)).model_dump()))
        except (json.JSONDecodeError, ValidationError) as e:
            res.append(("dlq", type(e).__name__))
    out.append("Ex2 extraction with repair: " + ", ".join(s for s, _ in res))
    return res


def ex3():
    reviews = make_reviews(2000)
    gold = gold_set(reviews)
    labs = llm_labels(MockLLM("claude-opus-5-5"), [g["text"] for g in gold])
    for th in [x / 100 for x in range(50, 100, 5)]:
        keep = [(lb, g) for lb, g in zip(labs, gold) if lb and lb["confidence"] >= th]
        acc = sum(lb["category"] == g["gold_category"] for lb, g in keep) / len(keep)
        if acc >= 0.98:
            out.append(f"Ex3 smallest threshold with >=98% accuracy: {th:.2f} "
                       f"(coverage {len(keep) / len(gold):.0%}, accuracy {acc:.3f})")
            return th, len(keep) / len(gold), acc
    return None


def guard_with_date(sql: str) -> str:
    safe = guard(sql)
    tree = parse_one(safe, read="duckdb")
    if any(t.name == "orders" for t in tree.find_all(exp.Table)):
        where = tree.args.get("where")
        if where is None or not any(c.name == "ordered_at" for c in where.find_all(exp.Column)):
            raise GuardError("queries on orders must filter on ordered_at")
    return safe


def ex4():
    qs = ["SELECT count(*) FROM orders",
          "SELECT count(*) FROM orders WHERE ordered_at >= TIMESTAMP '2026-12-01'",
          "SELECT name FROM restaurants",
          "SELECT o.status, count(*) FROM orders o WHERE o.status = 'delivered' GROUP BY 1"]
    res = []
    for q in qs:
        try:
            guard_with_date(q)
            res.append("allowed")
        except GuardError:
            res.append("blocked")
    out.append("Ex4 date-filter rule: " + ", ".join(res))
    return res


def ex5():
    from mcp import Client

    from foodrun_mcp import create_server
    from semantic import compile_query
    server, con = create_server()

    @server.tool()
    def restaurant_scorecard(name: str) -> dict:
        """GMV, AOV, late rate and cancel rate for one restaurant."""
        sql = compile_query({"metrics": ["gmv", "aov", "late_rate", "cancel_rate"],
                             "filters": [{"dimension": "restaurant", "op": "=", "value": name}]})
        cur = con.execute(sql)
        return dict(zip([d[0] for d in cur.description], cur.fetchone()))

    async def go():
        async with Client(server) as c:
            name = con.execute("SELECT name FROM restaurants ORDER BY restaurant_id LIMIT 1").fetchone()[0]
            r = await c.call_tool("restaurant_scorecard", {"name": name})
            return name, json.loads(r.content[0].text)
    name, card = asyncio.run(go())
    out.append(f"Ex5 restaurant_scorecard('{name}') via MCP: {card}")
    return card


class AlertingGateway(Gateway):
    def __init__(self, *a, alert_at=0.8, **k):
        super().__init__(*a, **k)
        self.alert_at, self.alerts = alert_at, []

    def classify(self, team, model, text, now):
        res = super().classify(team, model, text, now)
        t = self.teams.get(team)
        if t and t.spent >= self.alert_at * t.daily_budget_usd and team not in [a[0] for a in self.alerts]:
            self.alerts.append((team, now, round(t.spent, 4)))
        return res


def ex6():
    con = connect()
    m = "claude-opus-5-5"
    gw = AlertingGateway(con, {"growth": Team("growth", 0.05, 120, (m,))}, {m: [Provider("api", MockLLM(m))]})
    for i, r in enumerate(make_reviews(2000)[900:1100]):
        gw.classify("growth", m, r["text"], now=i * 4.0)
    first_402 = con.execute("SELECT min(t) FROM gateway_log WHERE status = '402_budget_exceeded'").fetchone()[0]
    out.append(f"Ex6 80% alert: {gw.alerts[0]} ; first 402 at t={first_402}")
    return gw.alerts[0], first_402


if __name__ == "__main__":
    for f in (ex1, ex2, ex3, ex4, ex5, ex6):
        f()
    text = "\n".join(out)
    print(text)
    save("solutions.txt", text)
    print("6/6 solutions ran")

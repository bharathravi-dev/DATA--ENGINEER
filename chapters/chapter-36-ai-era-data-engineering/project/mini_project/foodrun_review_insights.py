"""Mini project: FoodRun review insights, an incremental LLM pipeline with an eval gate,
PII redaction, a dead-letter queue, an MCP tool for agents, and a cost report.

Flow per run:  new raw reviews -> redact + injection flag -> classify (cache, retries)
               -> eval gate on the gold sample -> publish review_insights_daily (idempotent)
"""
import asyncio
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mcp import Client  # noqa: E402

from ai_pipeline import Cache, classify_texts  # noqa: E402
from common import PRICES, MockLLM, connect, load_reviews, make_reviews, save, table  # noqa: E402
from evals import gate, gold_set, metrics  # noqa: E402
from foodrun_db import build_warehouse  # noqa: E402
from foodrun_mcp import create_server  # noqa: E402
from redact import PATTERNS, injection_flag, redact  # noqa: E402

MODEL = "claude-opus-5-5"


def setup(con):
    con.execute("""CREATE TABLE stg_reviews (review_id VARCHAR PRIMARY KEY, city VARCHAR, review_date DATE,
                   rating INT, clean_text VARCHAR, redactions INT, injection BOOLEAN)""")
    con.execute("""CREATE TABLE review_labels (review_id VARCHAR, prompt_version VARCHAR, category VARCHAR,
                   sentiment VARCHAR, refund_requested BOOLEAN, confidence DOUBLE, PRIMARY KEY (review_id, prompt_version))""")
    con.execute("CREATE TABLE review_dlq (review_id VARCHAR, prompt_version VARCHAR, error VARCHAR)")
    con.execute("""CREATE TABLE review_insights_daily (review_date DATE, city VARCHAR, category VARCHAR, reviews INT,
                   negative_share DOUBLE, refund_requests INT, prompt_version VARCHAR)""")
    con.execute("CREATE TABLE run_log (run VARCHAR, version VARCHAR, new_rows INT, api_calls INT, cache_hits INT, "
                "dlq INT, usd DOUBLE, gate VARCHAR, published BOOLEAN)")


def table_hash(con, name):
    rows = con.execute(f"SELECT * FROM {name} ORDER BY ALL").fetchall()
    return hashlib.sha256(repr(rows).encode()).hexdigest()[:12]


def run(con, llm, cache, gold_ids, run_name, upto, version="v1", candidate=False):
    """candidate=True: a new prompt/model is scored on the gold sample only, so a bad change costs
    ~300 calls instead of a full backfill."""
    # 1. stage new reviews with PII removed before any model sees them
    new = con.execute("""SELECT review_id, city, CAST(created_at AS DATE), rating, text FROM raw_reviews
                         WHERE created_at < ? AND review_id NOT IN (SELECT review_id FROM stg_reviews)""",
                      [upto]).fetchall()
    for rid, city, d, rating, text in new:
        clean, counts = redact(text)
        con.execute("INSERT INTO stg_reviews VALUES (?,?,?,?,?,?,?)",
                    [rid, city, d, rating, clean, sum(counts.values()), injection_flag(clean)])
    # 2. classify everything staged but not yet labelled for this prompt version
    todo = con.execute("""SELECT review_id, clean_text FROM stg_reviews WHERE review_id NOT IN
                          (SELECT review_id FROM review_labels WHERE prompt_version = $v)
                          AND review_id NOT IN (SELECT review_id FROM review_dlq WHERE prompt_version = $v)""",
                       {"v": version}).fetchall()
    if candidate:
        todo = [(rid, t) for rid, t in todo if rid in set(gold_ids)]
    labels, dlq, st = asyncio.run(classify_texts(llm, [t for _, t in todo], cache, version))
    for rid, text in todo:
        if text in labels:
            lb = labels[text]
            con.execute("INSERT INTO review_labels VALUES (?,?,?,?,?,?)",
                        [rid, version, lb["category"], lb["sentiment"], lb["refund_requested"], lb["confidence"]])
        else:
            con.execute("INSERT INTO review_dlq VALUES (?,?,?)", [rid, version, dlq[text]])
    # 3. eval gate: labels for the frozen gold sample must pass before anything is published
    g = con.execute("""SELECT r.gold_category, l.category, r.gold_refund, l.refund_requested FROM review_labels l
                       JOIN raw_reviews r USING (review_id) WHERE l.prompt_version = ? AND l.review_id IN
                       (SELECT unnest(?))""", [version, gold_ids]).fetchall()
    m = metrics([x[0] for x in g], [x[1] for x in g])
    pos = [x for x in g if x[2]]
    refund_recall = sum(1 for x in pos if x[3]) / max(1, len(pos))
    ok, fails = gate(m, refund_recall)
    # 4. publish: rebuild the affected dates in one transaction (idempotent)
    if ok and not candidate:
        con.execute("BEGIN")
        con.execute("DELETE FROM review_insights_daily WHERE review_date IN (SELECT DISTINCT review_date FROM stg_reviews)")
        con.execute("""INSERT INTO review_insights_daily
                       SELECT s.review_date, s.city, l.category, count(*), round(avg((l.sentiment='negative')::INT), 3),
                              count(*) FILTER (WHERE l.refund_requested), l.prompt_version
                       FROM stg_reviews s JOIN review_labels l USING (review_id)
                       WHERE l.prompt_version = ? GROUP BY ALL""", [version])
        con.execute("COMMIT")
    con.execute("INSERT INTO run_log VALUES (?,?,?,?,?,?,?,?,?)",
                [run_name, version, len(new), st.api_calls, st.cache_hits, st.dead_letter, st.cost(MODEL),
                 f"PASS (gold n={len(g)})" if ok else "FAIL: " + "; ".join(fails), ok and not candidate])
    return st, ok


async def ask_agent(con):
    server, _ = create_server(con)

    @server.tool()
    def review_insights(city: str | None = None, category: str | None = None, top: int = 5) -> list[dict]:
        """Daily review insights (counts, negative share, refund requests) from the published gold table."""
        sql = ("SELECT city, category, sum(reviews) AS reviews, sum(refund_requests) AS refund_requests "
               "FROM review_insights_daily WHERE ($c IS NULL OR city = $c) AND ($k IS NULL OR category = $k) "
               "GROUP BY ALL ORDER BY reviews DESC LIMIT $n")
        cur = con.execute(sql, {"c": city, "k": category, "n": top})
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    answers = {}
    async with Client(server) as c:
        for q, args in [("Top review categories in Pune", {"city": "Pune", "top": 3}),
                        ("Refund requests for late deliveries, by city", {"category": "late_delivery", "top": 6})]:
            r = await c.call_tool("review_insights", args)
            data = r.structured_content["result"] if r.structured_content else json.loads(r.content[0].text)
            answers[q] = data
        r = await c.call_tool("query_metrics", {"metrics": ["late_rate"], "dimensions": ["city"],
                                                "order_by": "late_rate", "desc": True, "limit": 3})
        answers["Late-delivery rate from orders (to compare with complaints)"] = json.loads(r.content[0].text)["rows"]
    return answers


def main():
    out, checks = [], []
    reviews = make_reviews(2000)
    gold_ids = [g["review_id"] for g in gold_set(reviews)]
    con = connect()
    build_warehouse(con)
    load_reviews(con, reviews)
    setup(con)
    llm, cache = MockLLM(MODEL), Cache()

    run(con, llm, cache, gold_ids, "day 1 (1-5 Dec)", "2026-12-06")
    run(con, llm, cache, gold_ids, "day 2 (6-8 Dec)", "2026-12-09")
    h_before = table_hash(con, "review_insights_daily")
    st3, _ = run(con, llm, cache, gold_ids, "day 2 re-run", "2026-12-09")
    h_rerun = table_hash(con, "review_insights_daily")
    bad = MockLLM(MODEL, bias={"rider": "late_delivery"})
    _, ok_v2 = run(con, bad, cache, gold_ids, "prompt v2 candidate", "2026-12-09", version="v2",
                   candidate=True)
    h_after_v2 = table_hash(con, "review_insights_daily")

    out.append("== Runs ==")
    out.append(table(con.execute("SELECT run, version, new_rows, api_calls, cache_hits, dlq, round(usd, 4), gate, "
                                 "published FROM run_log").fetchall(),
                     ["run", "ver", "new_rows", "api_calls", "cache_hits", "dlq", "usd", "gate", "published"]))
    out.append("\n== review_insights_daily: 7-day totals by category ==")
    out.append(table(con.execute("""SELECT category, sum(reviews) reviews, round(sum(reviews * negative_share) / sum(reviews), 3)
                                     negative_share, sum(refund_requests) refunds FROM review_insights_daily
                                     GROUP BY 1 ORDER BY 2 DESC""").fetchall(),
                     ["category", "reviews", "negative_share", "refund_requests"]))

    answers = asyncio.run(ask_agent(con))
    out.append("\n== An agent asks through MCP ==")
    for q, rows in answers.items():
        out.append(f"Q: {q}\n" + table(rows))

    tok = con.execute("SELECT sum(usd) FROM run_log WHERE version = 'v1'").fetchone()[0]
    n_lab = con.execute("SELECT count(*) FROM review_labels WHERE prompt_version='v1'").fetchone()[0]
    n_dlq = con.execute("SELECT count(*) FROM review_dlq WHERE prompt_version='v1'").fetchone()[0]
    out.append(f"\n== Cost report ==\nv1 spend for {len(reviews)} reviews: ${tok:.4f} ({MODEL}, simulated tokens)")
    per_review = tok / len(reviews)
    out.append(table([dict(model=m, est_usd_per_1M_reviews=f"{per_review * 1e6 * PRICES[m][0] / PRICES[MODEL][0]:,.0f}",
                           with_batch_api=f"{per_review * 1e6 * PRICES[m][0] / PRICES[MODEL][0] * 0.5:,.0f}")
                      for m in PRICES]))

    # checks
    pii_left = sum(1 for (t,) in con.execute("SELECT clean_text FROM stg_reviews").fetchall()
                   if any(p.search(t) for p in PATTERNS.values()))
    total_ins = con.execute("SELECT sum(reviews) FROM review_insights_daily").fetchone()[0]
    direct = con.execute("SELECT city, category, sum(reviews), sum(refund_requests) FROM review_insights_daily "
                         "WHERE city='Pune' GROUP BY ALL ORDER BY 3 DESC LIMIT 3").fetchall()
    via_mcp = [tuple(r.values()) for r in answers["Top review categories in Pune"]]
    checks += [("every review labelled or dead-lettered", n_lab + n_dlq == len(reviews)),
               ("re-run made 0 API calls", st3.api_calls == 0),
               ("re-run left the gold table unchanged", h_before == h_rerun),
               ("bad prompt v2 failed the gate", not ok_v2),
               ("gold table unchanged after failed v2", h_after_v2 == h_before),
               ("no PII left in staged text", pii_left == 0),
               ("insights total = labelled reviews", total_ins == n_lab),
               ("MCP answer = direct SQL", via_mcp == [tuple(x) for x in direct])]
    out.append("\n== Checks ==")
    out += [f"{'PASS' if ok else 'FAIL'}  {name}" for name, ok in checks]
    text = "\n".join(out)
    print(text)
    save("mini_project_review_insights.txt", text)
    if not all(ok for _, ok in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()

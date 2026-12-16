"""Lab 07: route three teams' model traffic through an AI gateway with budgets, rate limits,
PII redaction, injection flags, caching, fallback on a provider outage, and an audit log."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import MockLLM, connect, make_reviews, save, table  # noqa: E402
from gateway import Gateway, Provider, Team  # noqa: E402

OPUS, HAIKU = "claude-opus-5-5", "claude-haiku-5-5"


def main():
    out = []
    con = connect()
    teams = {
        "ops-analytics": Team("ops-analytics", daily_budget_usd=1.00, rpm=600, models=(OPUS, HAIKU)),
        "growth": Team("growth", daily_budget_usd=0.05, rpm=120, models=(OPUS,)),
        "support-bot": Team("support-bot", daily_budget_usd=1.00, rpm=30, models=(HAIKU,)),
    }
    routes = {   # same model, two providers: direct API first, a cloud marketplace as fallback
        OPUS: [Provider("anthropic-api", MockLLM(OPUS), outage=(300, 420)), Provider("cloud-marketplace", MockLLM(OPUS))],
        HAIKU: [Provider("anthropic-api", MockLLM(HAIKU), outage=(300, 420)), Provider("cloud-marketplace", MockLLM(HAIKU))],
    }
    gw = Gateway(con, teams, routes)
    reviews = make_reviews(2000)

    # traffic over 15 simulated minutes
    for i, r in enumerate(reviews[:900]):                     # batch labelling, steady
        gw.classify("ops-analytics", OPUS, r["text"], now=i * 1.0)
    for i, r in enumerate(reviews[900:1100]):                 # analyst notebook, one call every 4 s
        gw.classify("growth", OPUS, r["text"], now=i * 4.0)
    for burst in range(5):                                    # chat bot bursts of 20 in 2 seconds
        for j, r in enumerate(reviews[1100 + burst * 20: 1120 + burst * 20]):
            gw.classify("support-bot", HAIKU, r["text"], now=burst * 180 + j * 0.1)
    gw.classify("support-bot", OPUS, reviews[0]["text"], now=10)      # model not allowed for this team
    gw.classify("intern-laptop", OPUS, reviews[0]["text"], now=10)    # unknown caller

    out.append("== Requests by team and status ==")
    out.append(table(con.execute("""SELECT team, status, count(*) n FROM gateway_log
                                     WHERE NOT (status = '503_upstream') GROUP BY ALL ORDER BY team, status""").fetchall(),
                     ["team", "status", "requests"]))
    out.append("\n== Spend vs budget ==")
    out.append(table([dict(team=t.name, budget_usd=f"{t.daily_budget_usd:.2f}", spent_usd=f"{t.spent:.4f}",
                           used=f"{t.spent / t.daily_budget_usd:.0%}") for t in teams.values()]))
    out.append("\n== Provider outage 300-420 s: who served the calls ==")
    out.append(table(con.execute("""SELECT CASE WHEN t BETWEEN 300 AND 420 THEN 'during outage' ELSE 'normal' END AS window,
                                            provider, status, count(*) FROM gateway_log WHERE status IN ('200', '503_upstream')
                                            AND provider <> 'cache' GROUP BY ALL ORDER BY 1, 2""").fetchall(),
                     ["window", "provider", "status", "attempts"]))
    s = con.execute("""SELECT sum(redactions), count(*) FILTER (WHERE redactions > 0), count(*) FILTER (WHERE injection),
                              count(*) FILTER (WHERE cache_hit), count(*) FROM gateway_log""").fetchone()
    out.append(f"\nPII items redacted before leaving the platform: {s[0]} in {s[1]} requests")
    out.append(f"Requests flagged for prompt injection: {s[2]} (labelled normally, routed to review)")
    out.append(f"Served from gateway cache: {s[3]} of {s[4]} log rows")
    out.append("\nWhat the log stores for one redacted request (no raw text, only a prompt hash):")
    out.append(table(con.execute("""SELECT team, model, provider, status, in_tok, out_tok, round(usd, 6) usd, redactions,
                                           prompt_sha FROM gateway_log WHERE redactions > 0 AND status = '200'
                                           AND provider <> 'cache' LIMIT 1""").fetchall(),
                     ["team", "model", "provider", "status", "in_tok", "out_tok", "usd", "redactions", "prompt_sha"]))
    text = "\n".join(out)
    print(text)
    save("lab_07_ai_gateway.txt", text)


if __name__ == "__main__":
    main()

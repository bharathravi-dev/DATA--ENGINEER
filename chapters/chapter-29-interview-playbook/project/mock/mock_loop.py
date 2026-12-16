"""Generate a realistic mock interview loop with questions and a scoring sheet.

    python mock/mock_loop.py --track product --level senior --seed 7
    python mock/mock_loop.py --track service --level mid --out ../results/my_loop.md

Tracks (from lesson 03/04): product (big-tech / product companies), gcc (global capability
centres of banks, retailers), service (IT services and consulting). The question pool is
the whole course (tools/question_index.py) plus this chapter's SQL and PySpark prompts.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE.parent / "analytics"), str(HERE.parent / "pyspark_live")]
from question_index import scan  # noqa: E402

LIVE_PROMPTS = [
    "Keep the latest record per key, ties broken by ingest id",
    "Second-highest order amount per city",
    "Sessionize clicks with a 30-minute gap",
    "Reconcile source vs target: missing, extra, changed rows",
    "Apply an SCD2 batch to a customer dimension",
    "7-day calendar rolling average with missing days",
    "Customers who ordered in every month",
    "Explode nested items and total quantity per SKU",
]
DESIGN_PROMPTS = [
    "Design FoodRun's order analytics platform: 5M orders/day, dashboards < 15 min fresh",
    "Design CDC from 40 Postgres databases into a lakehouse with SCD2",
    "Design real-time fraud scoring for payments, p99 < 200 ms",
    "Design an ad-click attribution pipeline with dedup and late clicks",
    "Design a multi-tenant SaaS analytics warehouse with per-tenant isolation",
    "Migrate a 2 PB on-prem Hadoop estate to the cloud in 12 months",
]
METRIC_PROMPTS = [
    "Orders dropped 12% week over week in Pune. Walk me through it.",
    "DAU is up but revenue is flat. What do you check?",
    "Checkout conversion on Android fell after a release. How do you find out why?",
    "The CEO's dashboard and Finance's report disagree on revenue by 3%. What do you do?",
]

# round name -> (minutes, chapter pool for theory questions, extra prompt list or None)
LOOPS = {
    "product": [("Recruiter screen", 20, [], None), ("SQL (live)", 45, [1], "sql"),
                ("Python / PySpark coding", 45, [2, 9, 10], "live"),
                ("Data modeling", 60, [4, 25], None), ("System design", 60, [22, 26], "design"),
                ("Product sense / metrics", 45, [29], "metric"), ("Behavioral / bar raiser", 45, [24, 28], None)],
    "gcc": [("Online test (SQL + Python MCQ)", 60, [1, 2], None), ("Technical 1: SQL + Spark", 60, [1, 8, 9, 11], "sql"),
            ("Technical 2: cloud, pipelines, scenarios", 60, [6, 7, 16, 18, 23], None),
            ("System design (senior+)", 60, [22, 25], "design"), ("Managerial", 45, [24, 28], None),
            ("HR", 30, [], None)],
    "service": [("Online assessment", 60, [1, 2], None), ("Technical: SQL, PySpark, project deep-dive", 60, [1, 9, 12], "sql"),
                ("Technical: cloud + tools on your resume", 45, [6, 16, 17, 18, 19], None),
                ("Client / managerial", 30, [23, 24], None), ("HR", 20, [], None)],
}
QUESTIONS_PER_ROUND = {"junior": 4, "mid": 5, "senior": 6, "staff": 6}
RUBRIC = ["Problem solving", "Correctness", "Communication", "Trade-offs", "Edge cases / testing"]


def build(track: str, level: str, seed: int | None) -> str:
    rnd = random.Random(seed)
    qs = scan()
    sql_titles = []
    try:
        from problems import PROBLEMS  # type: ignore
        sql_titles = [f"{p.title}: {p.prompt}" for p in PROBLEMS]
    except Exception:  # duckdb missing: still produce a loop
        pass
    extras = {"sql": sql_titles, "live": LIVE_PROMPTS, "design": DESIGN_PROMPTS, "metric": METRIC_PROMPTS}
    rounds = LOOPS[track]
    if level in ("junior",):
        rounds = [r for r in rounds if "design" not in r[0].lower() or track == "product"]
    total = sum(r[1] for r in rounds)
    out = [f"# Mock loop: {track} track, {level} level", "",
           f"{len(rounds)} rounds, {total} minutes. Answer out loud, time each round, then score it below.", ""]
    for i, (name, mins, chapters, kind) in enumerate(rounds, start=1):
        out += [f"## Round {i}: {name} ({mins} min)", ""]
        if kind and extras.get(kind):
            out.append(f"**Main problem:** {rnd.choice(extras[kind])}")
        pool = [q for q in qs if q.chapter in chapters]
        if level in ("senior", "staff"):
            hard = [q for q in pool if q.level == "🔴"]
            pool = hard + pool if hard else pool
        k = min(QUESTIONS_PER_ROUND[level] - (1 if kind else 0), len(pool))
        seen = set()
        picks = []
        for q in rnd.sample(pool, len(pool)):
            if q.text not in seen:
                seen.add(q.text)
                picks.append(q)
            if len(picks) == k:
                break
        for q in picks:
            out.append(f"- [Ch {q.chapter}] {q.level + ' ' if q.level else ''}{q.text}")
        if not chapters and not kind:
            out += ["- Walk me through your background in 2 minutes.", "- Why this company, why now?",
                    "- Notice period, current and expected compensation (see lesson 14 before answering)."]
        out += ["", "| " + " | ".join(RUBRIC) + " | Verdict |", "|" + "---|" * (len(RUBRIC) + 1),
                "| " + " | ".join(["/4"] * len(RUBRIC)) + " | Strong hire / Hire / No hire |", ""]
    out += ["## Debrief", "", "- Weakest round and why:", "- One thing to fix before the next mock:",
            "- Questions you couldn't answer (add them to your revision list):", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", choices=list(LOOPS), default="product")
    ap.add_argument("--level", choices=list(QUESTIONS_PER_ROUND), default="mid")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    text = build(a.track, a.level, a.seed)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()

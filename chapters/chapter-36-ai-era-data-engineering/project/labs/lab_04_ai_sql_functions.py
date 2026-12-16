"""Lab 04: AI functions inside SQL, the way Databricks ai_classify / Snowflake AI_CLASSIFY /
BigQuery AI.CLASSIFY work, simulated as a DuckDB UDF that calls MockLLM per row.

Lesson: an AI function in SQL is a paid API call per row. Filter first, dedupe, cache,
and materialise results instead of calling the function in every query.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_pipeline import build_prompt, cache_key, repair  # noqa: E402
from common import MockLLM, approx_tokens, connect, cost_usd, load_reviews, make_reviews, save, table  # noqa: E402

MODEL = "claude-opus-5-5"


class AIFunctions:
    def __init__(self, con, use_cache: bool):
        self.llm = MockLLM(MODEL)
        self.use_cache = use_cache
        self.cache: dict[str, str] = {}
        con.create_function("ai_classify", self.ai_classify, ["VARCHAR", "VARCHAR[]"], "VARCHAR",
                            side_effects=True)
        con.create_function("ai_count_tokens", lambda t: approx_tokens(build_prompt(t)), ["VARCHAR"], "BIGINT")

    def ai_classify(self, text: str, labels: list[str]) -> str:
        key = cache_key(text, MODEL, "sql-v1")
        if self.use_cache and key in self.cache:
            return self.cache[key]
        cat = repair(self.llm.complete(build_prompt(text)).text)["category"]
        cat = cat if cat in labels else "other"
        self.cache[key] = cat
        return cat

    def snapshot(self):
        return self.llm.calls, self.llm.input_tokens, self.llm.output_tokens


LABELS = "['late_delivery','food_quality','wrong_or_missing','rider','app_payment','praise']"


def measure(con, fns, name, sql):
    c0, i0, o0 = fns.snapshot()
    rows = con.execute(sql).fetchall()
    c1, i1, o1 = fns.snapshot()
    n = rows[0][0] if sql.lstrip().startswith("INSERT") else len(rows)
    return dict(query=name, rows=n, ai_calls=c1 - c0,
                usd=f"{cost_usd(MODEL, i1 - i0, o1 - o0):.4f}"), rows


def main():
    out = []
    con = connect()
    load_reviews(con, make_reviews(2000))

    fns = AIFunctions(con, use_cache=False)
    n, tok = con.execute("SELECT count(*), sum(ai_count_tokens(text)) FROM raw_reviews").fetchone()
    out.append(f"Dry run before spending: {n} rows, ~{tok:,} input tokens -> "
               f"~${cost_usd(MODEL, tok, n * 30):.2f} at {MODEL} prices (output ~30 tokens/row)")

    q_naive = f"SELECT review_id, ai_classify(text, {LABELS}) AS cat FROM raw_reviews"
    q_twice = (f"SELECT ai_classify(text, {LABELS}) AS cat, count(*) FROM raw_reviews "
               f"WHERE ai_classify(text, {LABELS}) <> 'praise' GROUP BY ALL")
    q_filtered = (f"SELECT review_id, ai_classify(text, {LABELS}) AS cat FROM raw_reviews "
                  "WHERE rating <= 2 AND created_at >= TIMESTAMP '2026-12-07'")
    q_distinct = (f"WITH u AS (SELECT DISTINCT text FROM raw_reviews), "
                  f"l AS (SELECT text, ai_classify(text, {LABELS}) AS cat FROM u) "
                  "SELECT r.review_id, l.cat FROM raw_reviews r JOIN l USING (text)")
    rows = []
    for name, q in [("A naive: every row", q_naive), ("B function in SELECT and WHERE", q_twice),
                    ("C filter first (rating<=2, last day)", q_filtered), ("D dedupe texts first", q_distinct)]:
        r, _ = measure(con, fns, name, q)
        rows.append(r)
    out.append("\n== Without a cache ==\n" + table(rows))

    # with cache + materialised table + incremental refresh
    con2 = connect()
    load_reviews(con2, make_reviews(2000))
    fns2 = AIFunctions(con2, use_cache=True)
    con2.execute("CREATE TABLE review_ai (review_id VARCHAR PRIMARY KEY, cat VARCHAR, labelled_at TIMESTAMP)")
    inc = (f"INSERT INTO review_ai SELECT review_id, ai_classify(text, {LABELS}), now() FROM raw_reviews "
           "WHERE review_id NOT IN (SELECT review_id FROM review_ai) AND created_at < TIMESTAMP '{cut}'")
    rows = []
    r, _ = measure(con2, fns2, "E materialise day 1-6 (cached UDF)", inc.format(cut="2026-12-07"))
    rows.append(r)
    r, _ = measure(con2, fns2, "F incremental: add day 7", inc.format(cut="2026-12-08"))
    rows.append(r)
    r, top = measure(con2, fns2, "G dashboards read the table",
                     "SELECT cat, count(*) n FROM review_ai GROUP BY cat ORDER BY n DESC")
    rows.append(r)
    out.append("\n== With cache + materialised table ==\n" + table(rows))
    out.append("\nCategory counts from the materialised table:\n" + table(top, ["category", "reviews"]))

    agree = con2.execute("SELECT avg((a.cat = r.gold_category)::INT) FROM review_ai a JOIN raw_reviews r "
                         "USING (review_id)").fetchone()[0]
    out.append(f"\nAgreement with gold labels (simulated): {agree:.1%}")
    out.append("Equivalent warehouse SQL (NOT RUN here): see real/ai_sql_functions.sql")
    text = "\n".join(out)
    print(text)
    save("lab_04_ai_sql_functions.txt", text)


if __name__ == "__main__":
    main()

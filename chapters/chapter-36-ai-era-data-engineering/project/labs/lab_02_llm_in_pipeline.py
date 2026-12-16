"""Lab 02: classify 2,000 FoodRun reviews with an LLM inside a batch pipeline.

Shows: content-hash cache, bounded concurrency, retries with backoff, JSON repair,
schema validation, dead-letter queue, token and cost accounting, incremental runs.
The model is the simulated MockLLM (no API key needed).
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_pipeline import Cache, classify_texts  # noqa: E402
from common import PRICES, USD_INR, MockLLM, connect, cost_usd, load_reviews, make_reviews, save, table  # noqa: E402

MODEL = "claude-opus-5-5"


def run(con, llm, cache, where: str, version: str = "v1", concurrency: int = 16):
    rows = con.execute(f"SELECT review_id, text FROM raw_reviews WHERE {where} "
                       "AND review_id NOT IN (SELECT review_id FROM review_labels WHERE prompt_version = $v) "
                       "AND review_id NOT IN (SELECT review_id FROM review_dlq WHERE prompt_version = $v) "
                       "ORDER BY review_id", {"v": version}).fetchall()
    labels, dlq, st = asyncio.run(classify_texts(llm, [t for _, t in rows], cache, version, concurrency))
    for rid, text in rows:
        if text in labels:
            lb = labels[text]
            con.execute("INSERT INTO review_labels VALUES (?,?,?,?,?,?,?,?)",
                        [rid, lb["category"], lb["sentiment"], lb["refund_requested"], lb["dish"], lb["confidence"],
                         llm.model, version])
        else:
            con.execute("INSERT INTO review_dlq VALUES (?,?,?,?)", [rid, text, dlq[text], version])
    return st


def describe(name, st):
    return dict(run=name, rows=st.rows, unique=st.unique_texts, cache_hits=st.cache_hits, api_calls=st.api_calls,
                retries=sum(st.retries.values()), repaired=st.repaired, dlq=st.dead_letter,
                in_tok=st.input_tokens, out_tok=st.output_tokens, usd=f"{st.cost(MODEL):.4f}")


def main():
    out = []
    reviews = make_reviews(2000)
    con = connect()
    load_reviews(con, reviews)
    con.execute("CREATE TABLE review_labels (review_id VARCHAR, category VARCHAR, sentiment VARCHAR, "
                "refund_requested BOOLEAN, dish VARCHAR, confidence DOUBLE, model VARCHAR, prompt_version VARCHAR)")
    con.execute("CREATE TABLE review_dlq (review_id VARCHAR, text VARCHAR, error VARCHAR, prompt_version VARCHAR)")
    llm, cache = MockLLM(MODEL), Cache()

    day1 = "created_at < TIMESTAMP '2026-12-06'"
    runs = [("1 day-1 backfill", run(con, llm, cache, day1))]
    st1 = runs[0][1]
    runs.append(("2 day-2 incremental", run(con, llm, cache, "TRUE")))
    runs.append(("3 re-run (nothing new)", run(con, llm, cache, "TRUE")))
    runs.append(("4 prompt v2 (all rows)", run(con, llm, cache, "TRUE", version="v2")))
    out.append("== Runs (model %s, simulated) ==" % MODEL)
    out.append(table([describe(n, s) for n, s in runs]))
    out.append("\nRetries in run 1 by reason: %s" % st1.retries)

    n = con.execute("SELECT count(*) FROM review_labels WHERE prompt_version='v1'").fetchone()[0]
    d = con.execute("SELECT count(*) FROM review_dlq WHERE prompt_version='v1'").fetchone()[0]
    out.append(f"v1 labelled rows: {n}, dead-letter rows: {d}, total {n + d} of {len(reviews)}")
    out.append("Dead-letter sample:\n" + table(con.execute(
        "SELECT review_id, error, left(text, 60) AS text FROM review_dlq WHERE prompt_version='v1' "
        "ORDER BY review_id LIMIT 3").fetchall(), ["review_id", "error", "text"]))

    acc = con.execute("""SELECT avg((l.category = r.gold_category)::INT), avg((l.sentiment = r.gold_sentiment)::INT),
                         avg((l.refund_requested = r.gold_refund)::INT)
                         FROM review_labels l JOIN raw_reviews r USING (review_id) WHERE prompt_version='v1'""").fetchone()
    out.append(f"\nAgreement with gold labels (simulated model): category {acc[0]:.1%}, sentiment {acc[1]:.1%}, "
               f"refund {acc[2]:.1%}")

    # concurrency: same work, fresh cache, different semaphore sizes
    out.append("\n== Concurrency (fresh cache, 2,000 rows) ==")
    texts = [r["text"] for r in reviews]
    for c in (1, 16, 64):
        t0 = time.perf_counter()
        _, _, st = asyncio.run(classify_texts(MockLLM(MODEL), texts, Cache(), "v1", c))
        out.append(f"concurrency={c:<3} calls={st.api_calls}  wall={time.perf_counter() - t0:5.2f}s")

    # cost projection: per-row averages from run 1, scaled to 1M reviews/month
    per_in = st1.input_tokens / max(1, st1.api_calls - st1.retries["rate_limit"])
    per_out = st1.output_tokens / max(1, st1.api_calls - st1.retries["rate_limit"])
    hit_rate = 1 - st1.unique_texts / st1.rows
    out.append(f"\n== Cost projection: 1,000,000 reviews/month ==\n"
               f"avg tokens per call: {per_in:.0f} in / {per_out:.0f} out; duplicate rate seen: {hit_rate:.0%}")
    proj = []
    for m in PRICES:
        full = cost_usd(m, int(per_in * 1e6), int(per_out * 1e6))
        cached = full * (1 - hit_rate)
        batch = cost_usd(m, int(per_in * 1e6), int(per_out * 1e6), batch=True) * (1 - hit_rate)
        proj.append(dict(model=m, no_cache_usd=f"{full:,.0f}", with_cache_usd=f"{cached:,.0f}",
                         cache_plus_batch_usd=f"{batch:,.0f}", cache_plus_batch_inr=f"{batch * USD_INR:,.0f}"))
    out.append(table(proj))
    text = "\n".join(out)
    print(text)
    save("lab_02_llm_in_pipeline.txt", text)


if __name__ == "__main__":
    main()

# 12: Solutions

Exercises 1–6 are checked by [project/solutions/solutions.py](project/solutions/solutions.py) (`6/6 solutions ran`). Output: [results/solutions.txt](project/results/solutions.txt).

---

## 1. Monthly cost
```
model              no_cache  cache   cache_batch
claude-opus-5-5    1164.0    768.24  384.12
claude-sonnet-5-5  582.0     384.12  192.06
claude-haiku-5-5   29.1      19.21   9.6
```
Opus: 141M input tokens × $4/M + 30M output × $20/M = $564 + $600 = $1,164. Output tokens are half the bill even though there are 4.7× fewer of them: keep replies short.

## 2. Extraction with repair
Results: `ok, ok, ok, dlq, dlq`. The fenced reply, the trailing comma and `"₹380"` are repaired locally. `"order_id": "12345"` fails the pattern and the reply with no amount fails as a missing field; both go to the DLQ, because guessing an order id or an amount would be worse than a gap.
```python
class RefundClaim(BaseModel):
    order_id: str = Field(pattern=r"^FR-\d{6}$")
    amount_inr: float = Field(gt=0)
    reason: str
```

## 3. Confidence threshold
`0.55`: 97% of reviews auto-accepted at 0.986 accuracy; the 3% below are mostly the simulated model's mistakes, which carry lower confidence. With a real model, check this on your gold set: self-reported confidence is often poorly calibrated.

## 4. Date-filter rule
`blocked, allowed, allowed, blocked`. The fourth query filters on `status` only, so it would scan every partition.
```python
if any(t.name == "orders" for t in tree.find_all(exp.Table)):
    where = tree.args.get("where")
    if where is None or not any(c.name == "ordered_at" for c in where.find_all(exp.Column)):
        raise GuardError("queries on orders must filter on ordered_at")
```

## 5. `restaurant_scorecard` over MCP
`{'gmv': 110729.37, 'aov': 738.2, 'late_rate': 0.2733, 'cancel_rate': 0.0783}` for the first restaurant. The tool reuses the semantic layer, so the definitions match `query_metrics` exactly.

## 6. Budget alert
Alert at t = 156 s (spent $0.0404 of $0.05); first 402 at t = 192 s. At 4 seconds per call, the alert gives the team 36 seconds, about 9 calls, of warning. In production, alert per day at 80% and 95%, and send the alert to the team channel and the platform owner.

## 7. AI function on a live dashboard view
Cost: every dashboard refresh, filter change and user re-runs the function on every row: 100 users × 10 refreshes × 1M rows = a billion calls. Consistency: the score can change between refreshes (model updates, non-determinism), so two people see different numbers. Design: an incremental job scores new reviews once into `review_sentiment(review_id, score, model, scored_at)`; the view joins that table; backfills are explicit, evaluated and announced.

## 8. Adding `packaging`
1. Update the labelling guide with a definition and borderline examples (packaging vs food quality).
2. Add at least 30–50 `packaging` reviews to the gold set; re-label existing gold rows that are really packaging; bump the gold set version.
3. Update the schema (`Literal[...]`), prompt and prompt version; this invalidates the cache, so plan the backfill cost.
4. Run the eval: per-class recall for `packaging` and for `food_quality` (which it takes rows from).
5. Update downstream: the insights table, dashboards, semantic layer, alert thresholds, MCP tool docs.
6. Decide on history: re-label the past (cost) or mark a taxonomy change date in the data.

## 9. Text-to-SQL for 460 users
- **Managers (60):** semantic layer only, through the BI tool's assistant or an agent over MCP. No raw SQL. Answers show the metric names used.
- **Analysts (400):** SQL generation in their IDE or notebook, shown before running, executed under their own role with row-level security. Generated SQL for shared reports goes through code review.
- **Guardrails:** read-only roles, gold layer only, PII masked, statement timeouts and cost caps, the guard checks from lesson 05.
- **Logs:** question, user, generated SQL or semantic request, result size, cost; weekly review of refusals (layer backlog) and corrected answers (eval set additions).
- **Eval:** 100+ real questions with gold answers, run on every model or layer change.

## 10. Prompt injection with a refund tool
1. **Separate privileges:** the agent that reads customer messages can only *propose* refunds; `issue_refund` lives behind a separate service that applies business rules (amount ≤ order value, one refund per order, limits per day).
2. **Human confirmation** for refunds above a small threshold, showing the original message and the order.
3. **Input handling:** messages are delimited and labelled as untrusted; known injection patterns are flagged; the model's tool arguments are validated (order belongs to this customer, amount ≤ paid).
4. **Monitoring:** alerts on unusual refund rates per agent, per hour; full audit of tool calls.

## 11. LLM vs classifier: decision outline
- **Criteria:** quality on the gold set (macro F1, worst-class recall), cost per 1M tickets, latency, maintenance (relabelling, retraining), data residency, explainability.
- **Experiment:** label 2,000 tickets (two annotators); train TF-IDF/logistic regression and a small fine-tuned transformer on 1,500; test on 500 alongside an LLM with a prompt tuned on separate examples; repeat on a month of newer tickets to test drift.
- **Show:** a table like lab 03's plus cost per million and p95 latency. Typical outcome: a classic model wins on stable, high-volume, narrow taxonomies; an LLM wins on new or changing categories, little labelled data, multiple languages and extraction tasks. Hybrids are common: classifier first, LLM for low-confidence cases.

## 12. Real run
Expect the real model's mistakes to look different from the simulation's (fewer on sarcasm, more on genuinely ambiguous reviews). Record cost from the response `usage` fields, not from the 4-characters-per-token estimate.

---

**Next:** [13: Interview Questions](13-interview-questions.md)

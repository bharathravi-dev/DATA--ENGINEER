# 10: Mini Project: FoodRun Review Insights

> FoodRun's ops team wants a daily table of what customers complain about, by city, with refund requests, and wants their AI assistant to answer questions from it. Build it as a production pipeline: incremental, idempotent, PII-safe, evaluated before publishing, exposed to agents through MCP, and costed.

**Code:** [project/mini_project/foodrun_review_insights.py](project/mini_project/foodrun_review_insights.py) · **Output:** [results/mini_project_review_insights.txt](project/results/mini_project_review_insights.txt)

---

## 1. Requirements
| # | Requirement |
|---|---|
| R1 | Each run processes only reviews not yet labelled; a re-run makes no model calls and changes nothing |
| R2 | No phone numbers, emails or UPI ids reach the model or the published tables |
| R3 | Every review ends up labelled or in a dead-letter queue |
| R4 | Labels are published only if they pass the eval gate on the frozen gold set |
| R5 | A new prompt is tested on the gold set before it labels anything else |
| R6 | `review_insights_daily` is rebuilt for affected dates in one transaction |
| R7 | An agent can query the insights through an MCP tool; answers match direct SQL |
| R8 | The run reports tokens and cost, with a projection for 1M reviews a month |

## 2. Design
```
raw_reviews ─► stg_reviews (redacted text, injection flag)          R2
                   │ new rows only                                   R1
                   ▼
            classify_texts (cache, semaphore, retries, repair) ─► review_dlq     R3
                   ▼
            review_labels (review_id, prompt_version, category, sentiment, refund, confidence)
                   ▼
            eval gate on gold sample ──fail──► stop, keep yesterday's table      R4, R5
                   ▼ pass
            review_insights_daily (date, city, category, reviews, negative_share, refunds)   R6
                   ▼
            MCP tool review_insights + query_metrics                                         R7
```

## 3. Output
```
run                  ver  new_rows  api_calls  cache_hits  dlq  usd     gate                                                   published
day 1 (1-5 Dec)      v1   1321      935        0           6    1.0504  PASS (gold n=204)                                      True
day 2 (6-8 Dec)      v1   679       359        185         3    0.412   PASS (gold n=298)                                      True
day 2 re-run         v1   0         0          0           0    0.0     PASS (gold n=298)                                      True
prompt v2 candidate  v2   0         247        0           2    0.2774  FAIL: macro_f1 0.855 < 0.9; recall[rider] 0.46 < 0.85  False
```
- Day 1 already covers 204 of the 300 gold reviews, so the gate can run from the first day.
- The **v2 candidate** was scored on the gold sample only: 247 calls ($0.28) instead of re-labelling 2,000 rows (lab 02 run 4: $1.47). It failed, so nothing was published.

```
== review_insights_daily: 7-day totals by category ==
category          reviews  negative_share  refund_requests
late_delivery     476      0.798           91
food_quality      407      0.826           85
praise            367      0.0             0
wrong_or_missing  296      0.794           63
app_payment       243      0.737           53
rider             202      0.594           30
```

An agent asks through MCP:
```
Q: Refund requests for late deliveries, by city
city       category       reviews  refund_requests
Hyderabad  late_delivery  88       21
Pune       late_delivery  83       14
...
Q: Late-delivery rate from orders (to compare with complaints)
city    late_rate
Pune    0.3422
Mumbai  0.3312
```
The agent can now connect two governed sources: complaint labels from reviews and the measured late rate from orders.

```
v1 spend for 2000 reviews: $1.4624 (claude-opus-5-5, simulated tokens)
model              est_usd_per_1M_reviews  with_batch_api
claude-opus-5-5    731                     366
claude-sonnet-5-5  366                     183
claude-haiku-5-5   18                      9

== Checks ==
PASS  every review labelled or dead-lettered
PASS  re-run made 0 API calls
PASS  re-run left the gold table unchanged
PASS  bad prompt v2 failed the gate
PASS  gold table unchanged after failed v2
PASS  no PII left in staged text
PASS  insights total = labelled reviews
PASS  MCP answer = direct SQL
```

## 4. Key code
Publish atomically, only after the gate:
```python
ok, fails = gate(metrics(gold_y, pred_y), refund_recall)
if ok and not candidate:
    con.execute("BEGIN")
    con.execute("DELETE FROM review_insights_daily WHERE review_date IN (SELECT DISTINCT review_date FROM stg_reviews)")
    con.execute("INSERT INTO review_insights_daily SELECT ... GROUP BY ALL", [version])
    con.execute("COMMIT")
```
Expose to agents:
```python
@server.tool()
def review_insights(city: str | None = None, category: str | None = None, top: int = 5) -> list[dict]:
    """Daily review insights (counts, negative share, refund requests) from the published gold table."""
```

## 5. Interview story (2 minutes)
"We labelled about a million reviews a month into six complaint types with an LLM. The pipeline is incremental and keyed by a content hash of model, prompt version and text, so re-runs are free and duplicates are paid once, which cut calls by a third. PII is redacted before anything leaves our platform. Every output is schema-validated; bad JSON is repaired locally or retried, and what still fails goes to a dead-letter queue, so the table is complete apart from known gaps. A frozen 300-review gold set gates every prompt or model change in CI; a 'be concise' prompt change once dropped rider recall from 0.98 to 0.46 and was blocked for about 30 cents instead of a full backfill. Results land in a daily insights table that dashboards read and our ops assistant queries through an MCP server with read-only, audited tools. Cost is tracked per run; batch API and caching put the projected bill at about half of the naive design."

## 6. Extensions
1. Store the cache and labels in Delta tables and run the pipeline as an Airflow task (Ch 16) or Databricks job.
2. Add `ai_extract`-style fields: dish and refund amount, with field-level evaluation.
3. Replace `MockLLM` with [real/claude_classify.py](project/real/claude_classify.py) on a 200-row sample and compare with the simulation.
4. Add a daily label-distribution check that alerts when any category moves more than 3 standard deviations (Ch 20).

---

**Next:** [11: Exercises](11-exercises.md)

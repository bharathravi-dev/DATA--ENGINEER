# 08: Using AI Coding Assistants Safely

> AI assistants write a large share of SQL and PySpark now. They are fast and usually right, and when they are wrong they are wrong in confident, plausible ways: a missing `WHERE`, a cartesian join, an overwrite that wipes partitions. Your job shifts from writing every line to specifying, reviewing and testing.

**Code:** [project/code_review.py](project/code_review.py), [project/labs/lab_08_review_ai_code.py](project/labs/lab_08_review_ai_code.py), [project/fixtures/ai_code/](project/fixtures/ai_code/) · **Output:** [results/lab_08_review_ai_code.txt](project/results/lab_08_review_ai_code.txt)

---

## 1. The lab: a static first filter
Eight files written to look like assistant output (six with problems, two clean), checked with `sqlglot` (SQL) and Python's `ast` (PySpark):
```
file                      block  warn  verdict
01_city_revenue.sql       1      1     REJECT        SELECT * + comma join with no join condition
02_cleanup_test_rows.sql  1      0     REJECT        DELETE FROM orders;  (no WHERE)
03_active_customers.sql   0      1     NEEDS REVIEW  NOT IN (subquery): empty result if the subquery has a NULL
04_fix_status.sql         1      0     REJECT        UPDATE without WHERE
05_daily_orders.sql       0      1     NEEDS REVIEW  CAST(ordered_at AS DATE) = ... blocks partition pruning
06_gmv_by_city_good.sql   0      0     OK
07_reviews_etl.py         2      5     REJECT        hard-coded password, crossJoin, collect(), toPandas(),
                                                     UDF instead of F.upper, inferSchema, overwrite without
                                                     dynamic partition overwrite
08_good_job.py            0      0     OK
```
The checker is about 100 lines. It catches mechanical mistakes so human review can focus on logic: is this the right grain, the right join key, the right business rule?

## 2. What assistants get wrong in data code
| Mistake | Why it is likely | How to catch it |
|---|---|---|
| Business rules (delivered only, exclude test orders) | Not in the code the assistant sees | Semantic layer; tests with known answers |
| Join keys and grain (fan-out after a join) | Column names look alike | Row-count assertions before/after joins |
| NULL semantics (`NOT IN`, `<>`, `COUNT(col)`) | Subtle SQL rules | Linters; tests with NULLs |
| Destructive writes (`overwrite`, `DELETE`, `DROP`) | "Make it work" bias | Static checks; dry runs; write to a branch or temp table |
| Performance (`collect`, Python UDFs, non-sargable filters) | Small sample data hides it | Plan review (`EXPLAIN`), staging data volumes |
| Secrets in code | Copied from examples | Secret scanning in CI |
| Made-up APIs or options | Plausible names | Run it; pin versions; read the docs |

## 3. A workflow that works
1. **Specify:** give the assistant the table schemas, grain, business rules and an example of expected output. Point it at your style guide or a `CLAUDE.md`/rules file in the repo.
2. **Generate small:** one model or function at a time, with tests.
3. **Check automatically:** formatter, linter (sqlfluff, ruff), the static checks above, secret scanning, unit tests (Ch 2 L16), data tests (Ch 17, Ch 20).
4. **Review like a colleague's PR:** grain, joins, filters, idempotency, cost.
5. **Run on real volumes in staging** before production; compare row counts and key metrics with the old version.

## 4. Team rules worth writing down
- No AI-generated code merges without a human reviewer and passing CI.
- Never paste production data, credentials or customer PII into an assistant that is not approved for it.
- Prefer assistants that run inside your repo with your tests (they can run the tests and see failures).
- Agents that can run commands get scoped credentials (dev/staging only) and no direct production write access.
- Keep a short rules file in the repo (naming, layers, banned patterns) so assistants follow house style.

## 5. Where assistants help most
Boilerplate (DDL, config, CI files), test cases, documentation and column descriptions, translating between dialects (Spark SQL ↔ Snowflake ↔ BigQuery; check with sqlglot), explaining unfamiliar code and query plans, and first drafts of migrations. These are high-volume, easy-to-verify tasks.

## Check yourself
1. Why can't a static checker catch "GMV should only count delivered orders"?
2. `df.write.mode("overwrite").partitionBy("review_date")` without dynamic partition overwrite: what happens to yesterday's partition?
3. Give two things an agent with shell access should never have.

---

**Next:** [09: Agent-Ready Data Platforms](09-agent-ready-data-platforms.md)

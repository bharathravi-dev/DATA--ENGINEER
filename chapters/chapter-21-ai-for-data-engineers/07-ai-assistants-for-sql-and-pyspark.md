# 07: Using AI Assistants for SQL and PySpark

> Assistants write a first draft of SQL and PySpark in seconds. They also write plausible joins that double-count, invent columns, and get time zones wrong. The skill is not prompting; it's giving the assistant the right context and validating what comes back as if a new teammate wrote it.

## What you'll learn
- A schema-aware prompt
- A validation harness: parse, read-only check, schema check, run, test against trusted numbers
- The four classic assistant bugs, caught one by one
- Habits for PySpark and for day-to-day productivity

**Lab:** [project/labs/lab_06_ai_assistant_sql_checks.py](project/labs/lab_06_ai_assistant_sql_checks.py) · output [results/labs/lab_06_ai_assistant_sql_checks.txt](project/results/labs/lab_06_ai_assistant_sql_checks.txt)

---

## 1. Context beats cleverness
The lab's prompt gives the model what a new teammate would need:
```
You write DuckDB SQL. Use only these tables and columns:
  orders(order_id INT, customer_id INT, city TEXT, amount DOUBLE, status TEXT, ordered_at TIMESTAMP)
  delivery_attempts(order_id INT, attempt INT, outcome TEXT)
Rules: SELECT only. status values are lower case ('delivered', 'cancelled', 'refunded').
ordered_at is a timestamp; filter months with >= start AND < next month start.
One row per order in orders; delivery_attempts has several rows per order.
Question: Delivered revenue and distinct customers per city for March 2026. Return only SQL.
```
Schema, **sample values**, **grain** ("one row per order"), and house rules. Catalog-connected assistants (Databricks Assistant and Genie, Snowflake Cortex Analyst with a semantic model, Amazon Q, Copilot in the IDE with your repo open) do this automatically from table comments and metadata, which is one more reason to write good column descriptions (Ch 20).

## 2. The harness
Five answers to the same question go through `validate()`:
1. **Parse** with sqlglot (in the target dialect).
2. **Read-only**: the tree must be a `SELECT` (exercise 12 extends this: one statement, allowed tables, forced `LIMIT`).
3. **Schema check**: `qualify()` resolves every column against the known schema, so hallucinated columns fail before anything runs.
4. **Run** it (in production: on a read-only role, against a sample or dev copy, with a timeout).
5. **Test** against an independently computed answer (here pandas; in real life a reconciliation total, a hand-checked small case or a dbt test).

```
A: PASS
B: FAIL test: got {'Delhi': (700.0, 1), 'Pune': (1560.0, 2)}, expected {..., 'Pune': (930.0, 2)}
C: REJECT schema check: Column 'total_amount' could not be resolved.
D: FAIL test: got {}, expected {...}
E: REJECT not read-only: Delete statement
```

## 3. The classic bugs
| Candidate | Bug | Why it's dangerous | Caught by |
|---|---|---|---|
| B | **join fan-out**: joining `delivery_attempts` (several rows per order) and summing `amount` | runs fine, looks plausible, Pune is 68% too high | test against trusted numbers |
| C | **hallucinated column** `total_amount`; `month(...) = 3` also matches every March | | schema check |
| D | **wrong literal** `'Delivered'`; `BETWEEN '2026-03-01' AND '2026-03-31'` drops everything after midnight on the 31st | empty or slightly-off results | test |
| E | **a write** | data loss | read-only check + a read-only role |
Same list as for human-written SQL (Ch 1), just produced faster. Only B looks fine to a casual reviewer, which is why the test matters more than the review.

## 4. PySpark
Generated PySpark has its own favourite mistakes:
- `collect()` or `toPandas()` on big data; Python UDFs where a built-in function exists (Ch 9, 11).
- Joins without thinking about skew or broadcast; `count()` calls everywhere that trigger extra jobs.
- `withColumn` in a loop for 200 columns (one `select` is better).
- Window functions without a partition (everything on one executor).
- Code written for an older Spark API.
Treat it exactly like Ch 9 lesson on testing: small input DataFrames, `assertDataFrameEqual`, and a look at the physical plan (`explain()`) for anything that touches big tables.

## 5. Day-to-day habits
- **Ask for explanation and edge cases**: "What does this do with nulls, duplicates, late data, time zones?" Often the assistant finds its own bug.
- **Give it the error**: paste the stack trace and the relevant code; ask for the cause before the fix.
- **Use it for the boring parts**: boilerplate DDL, regexes (with tests), docstrings, unit test scaffolds, converting SQL dialects (sqlglot can do this deterministically too), reading unfamiliar code.
- **Never paste secrets or customer data** into an assistant your company hasn't approved.
- **Review like a pull request**: you own the code it wrote. If you can't explain it in an interview, don't ship it.
- **Text-to-SQL for business users** (Genie, Cortex Analyst) works only on a curated semantic layer: certified tables, metric definitions, synonyms, example questions with verified SQL. That curation is data engineering work.

## Check yourself
1. Which candidate would a quick code review most likely approve, and what catches it?
2. Write three rules you'd add to the prompt for FoodRun's warehouse.
3. Why run generated SQL under a read-only role even with a read-only parser check?
4. What's the PySpark equivalent of the "test against trusted numbers" step?

---

**Next:** [08: Feature Stores and MLOps Awareness (MLflow) ➕](08-feature-stores-and-mlops.md)

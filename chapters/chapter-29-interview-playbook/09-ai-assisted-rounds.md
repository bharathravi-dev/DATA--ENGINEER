# 09: AI-Assisted Interview Rounds

> Some companies now allow, or require, an AI coding assistant in a round. What's graded isn't whether you can get the assistant to write code. It's whether you can **frame the problem, check its output, catch its mistakes and explain the final answer**. On the job, that's the real skill too: AI writes the first draft, and the engineer owns whether it's correct.

**Code:** [project/analytics/ai_review.py](project/analytics/ai_review.py) has six SQL answers of the kind an assistant writes. Every one runs without error, looks reasonable, and is wrong. Find each bug by reading, then run the script to see the size of the error.

---

## 1. Formats you might meet
| Format | What it looks like | What's graded |
|---|---|---|
| AI allowed, optional | Normal coding round; you may use an assistant | Same as normal, plus how you check its output |
| AI-native round | You narrate while prompting an assistant to build something in 45 min | Decomposition, prompts, verification, judgment |
| "Review the AI's code" | You're given generated code to debug or review | Finding bugs, edge cases, explaining fixes |
| No AI, explicitly | Classic round; using AI is cheating | Fundamentals |

**Always ask** at the start: "Can I use an assistant here, and should I narrate how I use it?" Never use one when it isn't allowed. Many companies run detection and treat it as dishonesty.

## 2. The verify loop (say it out loud)
1. **Frame:** write the grain, inputs, edge cases and expected output *before* prompting. Give the assistant the schema and constraints.
2. **Generate:** ask for one step at a time, not the whole solution.
3. **Read:** check the join type, the window's `PARTITION BY`, the frame, the denominator, the tie-breaks and null handling.
4. **Test:** run on a tiny hand-made input with a known answer, and on an edge case (missing day, tie, null, duplicate).
5. **Explain:** state in your own words why it's correct and where it would break at scale.

## 3. Bugs assistants make again and again
| Bug | Example in `ai_review.py` | How you catch it |
|---|---|---|
| Summing distinct counts | A1: MAU as SUM of DAU | "Can one user be counted twice?" |
| INNER JOIN that changes the denominator | A2: retention far too high | Check the cohort size against `SELECT COUNT(*) FROM users` |
| Window missing `PARTITION BY` | A3: streaks across all users | Read every `OVER (...)` clause |
| Rows frame where days are missing | A4: correct on full data, wrong for one restaurant | Test on sparse data |
| Ties and no deterministic order | A5: RANK on rounded values | Ask "what if two values are equal?" |
| Wrong denominator | A6: conversion over all sessions | Restate the metric's definition |
| Invented APIs or options | Plausible but non-existent function or config name | Check the docs, or run it |
| Silent type coercion | String dates compared as text | Check types with `DESCRIBE` |

```bash
cd project && python analytics/ai_review.py
# A1 (P02) MAU as a sum of DAU: WRONG (75 rows vs 75 expected)
# A4 (P11) Rolling 7 days without a calendar: WRONG (34 rows vs 72 expected)
```

## 4. Prompting that works in a round
- Give context: "DuckDB. Table `events(user_id, session_id, event_time, event)`. Grain is one row per event."
- Give constraints: "Use window functions, no UDFs. Break ties by `restaurant_id`."
- Ask for tests: "Write 3 test cases with expected output, including a missing day."
- Ask it to critique: "What edge cases does this query get wrong?" Then verify that too.

## 5. Using AI on the job (also asked in behavioral rounds)
"How do you use AI tools?" is now a common question. A good answer covers:
- **Where:** boilerplate, first drafts of SQL and tests, explaining unfamiliar code, writing docs.
- **Guardrails:** never paste secrets or customer data into tools that aren't approved; review every line; tests before merge.
- **Proof:** "It cut my time to write dbt tests by about half. I still review every model, and caught two wrong joins last month."

Ch 21 lesson 07 covers AI assistants for SQL and PySpark in depth, and Ch 36 (when added) goes further into AI-era data engineering.

## Check yourself
1. What five steps make up the verify loop?
2. Why does A4 pass on the full data but fail for one restaurant?
3. What do you ask at the start of a round about AI use?

---

**Next:** [10: Resume, LinkedIn and the Recruiter Screen](10-resume-linkedin-recruiter-screen.md)

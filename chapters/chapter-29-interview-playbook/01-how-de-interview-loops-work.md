# 01: How Data Engineering Interview Loops Work

> Before you prepare *what* to say, know *where* you'll say it. A loop is a series of rounds, each scored by a different person on a different skill. You get the offer by clearing the bar in most rounds and failing none badly.

---

## 1. The typical loop in 2026
| Stage | Length | What's tested | How people fail |
|---|---|---|---|
| Recruiter screen | 15–30 min | Background, motivation, notice period, compensation, visa | Rambling; quoting a number too early (lesson 14) |
| Online assessment (OA) | 60–90 min | SQL + Python on HackerRank/CodeSignal, sometimes MCQs on Spark/cloud | Running out of time on one problem |
| Technical phone screen | 45–60 min | Live SQL and Python, basic pipeline questions | Silent coding; not testing edge cases |
| Take-home (about 1 in 4 companies) | 2–8 hrs | A small, real pipeline | Over-engineering; no README; no tests (lesson 08) |
| Onsite / virtual loop | 4–6 hrs, 4–6 rounds | SQL depth, coding, data modeling, system design, behavioral | One weak round with no strong rounds to balance it |
| Hiring committee / debrief | — | Your interviewers' written feedback is compared | Mixed signals: "good but unclear on X" |
| Team match / HR | 30 min | Fit, offer | Accepting the first number |

**What changed recently:** loops grew from 3–4 rounds to 5–7. Window functions and idempotent `MERGE` are now **baseline** expectations, not bonus points. Modeling depth (grain, SCD) is expected at senior level. Some companies added **AI-assisted rounds** where you use an assistant and are graded on how you check its output (lesson 09). There's less Spark API trivia and less LeetCode-hard; business reasoning matters more.

## 2. How each round is scored
Most companies use a 4-point scale per signal, written up within 24 hours:

| Score | Meaning |
|---|---|
| 4 Strong hire | Solved it, explained trade-offs unprompted, handled follow-ups |
| 3 Hire | Solved it with small hints; clear communication |
| 2 Lean no | Partial solution, or correct but couldn't explain why |
| 1 No hire | Stuck, wrong, or poor collaboration |

The signals are almost always the same five: **problem solving, correctness, communication, trade-offs, testing/edge cases**. The mock sheet in [project/mock/mock_loop.py](project/mock/mock_loop.py) uses exactly these.

## 3. The five-step routine for any technical round
1. **Clarify** (2–3 min): grain, volume, nulls, duplicates, time zone, expected output. Write the assumptions down.
2. **Example**: a 3–5 row input and the output you expect.
3. **Plan out loud**: "I'll dedupe first with `ROW_NUMBER`, then aggregate." Wait for a nod.
4. **Write**: readable names, CTEs, one step at a time.
5. **Test and extend**: run your example by hand, then say what breaks at 100× scale and how you'd fix it.

## 4. What "senior" sounds like in any round
- You ask about **grain and volume** before writing anything.
- You mention **idempotency, late data and backfills** without being asked.
- You give **numbers**: "about 5M rows/day, 2 GB compressed, one partition per day".
- You name the **trade-off** and choose: "A full rebuild is simpler; I'd go incremental above about 50 GB."
- You **own** the outcome in behavioral answers ("I decided", not "we did").

## 5. Prep budget (8–10 weeks part-time)
| Week | Focus | Chapters |
|---|---|---|
| 1–2 | SQL patterns + product-analytics SQL | Ch 1, lesson 05 here |
| 3 | Python + PySpark live coding | Ch 2, Ch 9, lesson 07 |
| 4 | Modeling | Ch 4 |
| 5–6 | System design + scenarios | Ch 22, 23, 26 |
| 7 | Tools on your resume (Spark, Airflow, cloud, dbt) | Ch 8–18 |
| 8 | Behavioral + project pitch | Ch 24 |
| 9–10 | Mocks, revision sheets, the master question index | lessons 11–13, 15 |

## Check yourself
1. Name the five signals almost every round scores.
2. What do you do in the first 3 minutes of a SQL round?
3. Give two things that make an answer sound senior.

---

**Next:** [02: Levels and What Each One Is Expected to Show](02-levels-and-expectations.md)

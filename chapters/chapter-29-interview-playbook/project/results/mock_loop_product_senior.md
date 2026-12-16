# Mock loop: product track, senior level

7 rounds, 320 minutes. Answer out loud, time each round, then score it below.

## Round 1: Recruiter screen (20 min)

- Walk me through your background in 2 minutes.
- Why this company, why now?
- Notice period, current and expected compensation (see lesson 14 before answering).

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Round 2: SQL (live) (45 min)

**Main problem:** Rolling 7-day revenue: Daily revenue and the rolling 7-day sum, with zero-revenue days filled in.
- [Ch 1] COALESCE vs ISNULL vs NVL vs IFNULL?
- [Ch 1] What are the isolation levels and the anomalies they prevent?
- [Ch 1] Normalization: 1NF, 2NF, 3NF?
- [Ch 1] Why not FLOAT for money?
- [Ch 1] What would you use Redis for in a data platform?

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Round 3: Python / PySpark coding (45 min)

**Main problem:** Keep the latest record per key, ties broken by ingest id
- [Ch 2] What is a lambda?
- [Ch 9] Why pass values to `pivot`?
- [Ch 9] How do you handle the ambiguous column error after a join?
- [Ch 9] Do NULL keys match in a join?
- [Ch 10] How do you turn a struct into a JSON string and why?

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Round 4: Data modeling (60 min)

- [Ch 4] 🔴 What are the trade-offs of Kimball, Data Vault and OBT? When would you use each?
- [Ch 25] Lambda vs kappa?
- [Ch 25] What is a data contract?
- [Ch 4] 🔴 Design a warehouse for an e-commerce company in 30 minutes. How do you start?
- [Ch 4] 🟡 How do you model a ragged or variable-depth hierarchy (org chart, chart of accounts)?
- [Ch 25] How do you fix a wrong read model?

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Round 5: System design (60 min)

**Main problem:** Design CDC from 40 Postgres databases into a lakehouse with SCD2
- [Ch 26] Exactly-once into a lakehouse?
- [Ch 22] Batch pipeline for 1B events/day (lesson 03)
- [Ch 26] Network design for a lakehouse?
- [Ch 26] What is crypto-shredding?
- [Ch 22] A RAG knowledge platform for customer support (Ch 21)

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Round 6: Product sense / metrics (45 min)

**Main problem:** Orders dropped 12% week over week in Pune. Walk me through it.
- [Ch 29] 🟡 How do you find users active N days in a row?
- [Ch 29] 🟢 What makes a good metric?
- [Ch 29] 🟢 How do you compute DAU, and why start from distinct (user, day)?
- [Ch 29] 🟡 What is DAU/MAU and what does it tell you?
- [Ch 29] 🔴 Explain Simpson's paradox with a real example.

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Round 7: Behavioral / bar raiser (45 min)

- [Ch 24] Explain your project end to end. (2 minutes, then deeper)
- [Ch 28] What's a decision you got wrong?
- [Ch 24] A time you received critical feedback.
- [Ch 24] Tell me about yourself. (90 seconds: present role/learning, past, why this role)
- [Ch 24] How would this run in SQL / Spark? (dedup → ROW_NUMBER, top-k → window, join → hash join)
- [Ch 24] A time you dealt with ambiguous requirements.

| Problem solving | Correctness | Communication | Trade-offs | Edge cases / testing | Verdict |
|---|---|---|---|---|---|
| /4 | /4 | /4 | /4 | /4 | Strong hire / Hire / No hire |

## Debrief

- Weakest round and why:
- One thing to fix before the next mock:
- Questions you couldn't answer (add them to your revision list):

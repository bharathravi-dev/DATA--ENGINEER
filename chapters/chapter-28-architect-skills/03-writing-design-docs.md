# 03 · Writing Design Docs ⭐⭐

> Lab: [lab_03_design_docs.py](project/labs/lab_03_design_docs.py) · output: [results](project/results/labs/lab_03_design_docs.txt) · tool: [design_doc.py](project/tools/design_doc.py) · example: [finance_revenue_design.md](project/docs/finance_revenue_design.md)

A design doc is how an architect's thinking reaches people who weren't in the room, and how a decision survives after the people leave. It's not a description of technology. It is an argument: here's the problem, here are the options, here's what we chose and why.

## 1. The sections

| Section | Answers | Common mistake |
|---|---|---|
| **Summary** | Problem, proposal, cost, timeline, the ask; under 120 words | A paragraph of technology names |
| **Context** | What exists today, why now | Skipped: reviewers lack the background |
| **Goals / Non-goals** | What success is; what this will *not* do | No non-goals, so scope grows without limit |
| **Requirements** | Numbers from lesson 01 | "Real-time, accurate, scalable" |
| **Options** | At least two real options, including the simplest, compared on the same columns | One option, presented as the answer |
| **Decision** | Which option and why, in two or three sentences | Restating the option |
| **Architecture** | Diagrams (lesson 02) and the flow in words | "See diagram (to be drawn)" |
| **Cost** | Monthly money, with assumptions, at today's and future scale | Missing, or "cheap" |
| **Risks** | Each with a mitigation or an owner | A list of worries |
| **Rollout** | Phases, each with an exit criterion | "Go live when ready" |
| **Open questions** | What's undecided, who decides, by when | Hidden |

## 2. Lint first, review second

The lab runs the checks a good reviewer does first, so the human review can be about the design:

```
Lint docs/weak_design.md
  [missing section] Goals / Non-goals / Decision / Cost / Risks / Open questions
  [long summary] 135 words; a reader decides in 120
  [one option] compare at least two real options in a table (doing nothing counts)
  [requirement without a number] - Real-time
  [big-bang rollout] split delivery into phases, each with an exit criterion
  [vague word] 'real-time', 'fast', 'accurate', 'scalable', 'secure', 'asap', 'all data', 'highly available'
  -> 20 problem(s): send back before review

Lint docs/finance_revenue_design.md
  -> PASS: ready for human review
```

Read the [good example](project/docs/finance_revenue_design.md) end to end. Notice:
- It starts from Finance's problem (3 analyst-days per close).
- It compares three options, including keeping the spreadsheets.
- It says what it won't do.
- Every requirement and every cost line has a number.

## 3. Writing tips
- **Write the summary last, put it first.** Many readers stop there.
- **One idea per paragraph; short sentences.** Lesson 04 measures this.
- **Make the options fair.** If option A is a straw man, reviewers stop trusting the doc.
- **Show your numbers' assumptions** so a reviewer can change one and see the effect.
- **Date it and give it a status** (draft, in review, accepted, superseded). Decisions go into ADRs (Ch 25 lesson 08) that point back to the doc.
- **Short is a feature.** Two to six pages for most designs; put detail in appendices.

## 4. The review process
1. Share early as a draft with 2–3 reviewers you trust ("is this the right problem?").
2. Ask the wider group to comment in writing over a few days.
3. Hold one meeting for open disagreements only.
4. Record the decision (ADR), update the status, and link it from the catalog or repo.

## Interview angle
"How do you document architecture decisions?" A design doc with context, goals and non-goals, numeric requirements, at least two options compared on the same criteria, a decision with reasons, cost, risks with mitigations and a phased rollout. Decisions are kept as ADRs.

---

**Next:** [04 · Explaining Trade-offs to Non-technical People](04-explaining-tradeoffs-to-non-technical-people.md)

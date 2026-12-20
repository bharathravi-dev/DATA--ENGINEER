# 09 · The Architect Practice Ladder ⭐⭐

> Lab: [lab_08_practice_ladder.py](project/labs/lab_08_practice_ladder.py) · output: [results](project/results/labs/lab_08_practice_ladder.txt)

The roadmap ends with four practice steps. Reading about architecture doesn't make you an architect; producing artifacts that others review does.

## Step 1: Re-draw each portfolio project and write ADRs
For each portfolio project (the course's [Project 1](../../DATA_ENGINEERING_ROADMAP.md#project-1) and [Project 2](../../DATA_ENGINEERING_ROADMAP.md#project-2), plus the mini projects you extended):
1. Write a model YAML like [foodrun_platform.yaml](project/models/foodrun_platform.yaml) and render C4 level 1 and 2 plus a data-flow diagram with `tools/diagrams.py`.
2. Write one ADR per key decision (table format, batch vs stream, warehouse choice, orchestration) with Ch 25's [adr.py](../chapter-25-architecture-patterns/project/adr.py). The lab writes an example: *ADR 0002: micro-batch streaming for the city ops view, not sub-second streaming*.
3. Add a "Design" section to each project README linking the diagrams and ADRs. Interviewers read this.

## Step 2: A one-page design doc for FoodRun from 1,000 to 10 million orders a day
This is the [mini project](10-mini-project-foodrun-design-doc.md). It covers requirements, diagrams, options, the architecture at four scales, a cost estimate, risks and a phased rollout.

## Step 3: Critique a public reference architecture
Pick one from the Databricks, AWS, Azure or GCP architecture centres. Score it with the lab's 12-point rubric:

```
Streaming analytics lakehouse (vendor reference): shows 4/12 rubric items
questions it leaves open (these are the critique):
  - Which users, freshness and correctness was this designed for? Do mine match?
  - At what volume was it tested? What breaks first at 10x?
  - What does it cost per month at my volume? Which component dominates?
  - What happens when a stream job, a broker or a region fails? RPO/RTO?
  ...
```

Reference architectures show components well. They usually leave out requirements, cost, failure modes and ownership, which are the parts an architect is paid for. Write a one-page critique: what it gets right, what it leaves open, and what you would change for FoodRun. (The lab's reference is a generic example written for this course. Do the exercise on a real one.)

## Step 4 (optional, later): a cloud architect certification
For example AWS Certified Solutions Architect (Associate, then Professional), Microsoft Azure Solutions Architect Expert, or Google Professional Cloud Architect. ⚠️ VERIFY current names, exam codes and prerequisites on the vendor sites before booking; they change. A certification helps get past CV filters. The portfolio from steps 1–3 is what gets you through the interview.

## Keep practising
- One design doc per quarter on a real problem at work, reviewed by someone senior.
- One architecture review per month, of someone else's design.
- Read postmortems (many companies publish them) and ask: which NFR or decision failed?
- Teach: write up one lesson learned per month. Explaining exposes gaps.

---

**Next:** [10 · Mini Project: FoodRun's Data Platform Design Doc, 1,000 to 10 Million Orders a Day](10-mini-project-foodrun-design-doc.md)

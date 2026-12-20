# 11 · Exercises

> ✅ = the solution is checked by code in [solutions/solutions.py](project/solutions/solutions.py). The rest are writing and judgement exercises; compare with [12-solutions.md](12-solutions.md) and, better, ask someone to review your answer.

## Requirements and diagrams (lessons 01–02)
1. Interview a friend or colleague about a report they use. Write v0 (what they said) and v1 (after your questions) and run the linter on both.
2. ✅ Rewrite `ml-v0` from [foodrun_requirements.yaml](project/models/foodrun_requirements.yaml) so it passes the requirements lint.
3. For `finance-v1`, list three questions you would still ask, and why.
4. ✅ Freshness target 5 minutes p95, with fixed stages ingest 15 s, processing 40 s, commit 10 s, cache 60 s, and 20% margin. What is the longest trigger interval?
5. Draw the C4 context and container diagrams for your own Project 1 as a YAML model and render them.
6. ✅ Add a check to `diagrams.check`: every person must receive at least one flow.

## Design docs and trade-offs (lessons 03–04)
7. Fix [weak_design.md](project/docs/weak_design.md) until the linter passes. Keep the author's intent where it is sensible.
8. ✅ Add a lint rule: Non-goals needs at least two bullets.
9. Write the CFO version of ADR 0002 (lab 08) in under 80 words.
10. ✅ Rewrite this for a non-technical reader, reaching reading ease 60+ with no jargon: "Leveraging CDC into Kafka and an idempotent Spark micro-batch with MERGE upserts, the lakehouse achieves sub-two-minute p95 latency for downstream consumers."
11. Find a trade-off from your own work and present it in the five-part structure of lesson 04.

## Estimation (lesson 05)
12. ✅ For a task estimated (6, 10, 20) days, compute the PERT mean and standard deviation and the triangular mean. Why are both above 10?
13. ✅ With "most likely" durations, how long does the FoodRun plan take with 2 engineers?
14. Your manager asks for "one date". Write the two-sentence answer that gives P50 and P85 without sounding evasive.

## Reviews, mentoring and stakeholders (lessons 06–08)
15. ✅ Add a review rule that flags `.collect()` as major, with a comment that teaches.
16. Review a real pull request (yours or open source) using the severity table. Keep it to five comments plus one grouped line.
17. ✅ If capacity is raised to 70 days, how much is left after the yeses, and does the 3-day alternative for R2 fit?
18. Write the "no" message to the Sales VP for R4 (partner restaurants want raw table access), in under 120 words.

## Cost and capstone (lessons 09–10)
19. ✅ At 10M orders/day, apply a 30% reserved-capacity discount to stream compute and Kafka. What are the new monthly cost and cost per 1,000 orders?
20. Write a one-page critique of a real reference architecture from a cloud architecture centre using the lab 08 rubric.

---

**Next:** [12 · Solutions](12-solutions.md)

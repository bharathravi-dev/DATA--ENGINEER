# 01: A Framework for Data System Design Interviews

> A design round isn't a quiz with one right answer. It's 45–60 minutes of showing how you think: clarify, estimate, sketch, go deep where it matters, and name the trade-offs. Having a fixed structure frees your head for the actual problem.

## What you'll learn
- The five phases and how long each takes
- The 8 points to cover every time (the roadmap's list)
- Questions to ask before drawing anything
- How to talk about trade-offs and handle "what if" follow-ups

---

## 1. The five phases (for a 45-minute round)
| Phase | Minutes | What you do | What they're checking |
|---|---|---|---|
| 1. Clarify | 5–8 | Ask about users, use cases, volume, latency, correctness, retention, constraints | You don't build the wrong thing |
| 2. Estimate | 3–5 | events/s, bytes/day, storage/year, peak (lesson 02) | You think in numbers |
| 3. High-level design | 10 | Draw ingestion → storage → processing → serving → monitoring; name technologies | You know the building blocks |
| 4. Deep dives | 15 | 2–3 hard parts: late data, exactly-once, skew, schema changes, backfills | Depth, real experience |
| 5. Wrap-up | 3–5 | Failure modes, monitoring, cost, how it grows 10×, what you'd do next | Senior judgement |
Say which phase you're in ("Let me check requirements first, then estimate"). It keeps you and the interviewer in sync.

## 2. The 8 points, every time
| Point | Questions to answer |
|---|---|
| **Volume** | events/day, peak/s, bytes, growth; how many sources and consumers |
| **Latency** | how fresh must results be: seconds, minutes, next morning? Per consumer |
| **Schema evolution** | who changes schemas, how often; registry, compatibility rules, contracts |
| **Failure handling** | retries, dead-letter queues, checkpoints, partial failures, poison messages |
| **Idempotency** | can every step rerun without duplicates? keys, MERGE, partition overwrite |
| **Cost** | storage vs compute, always-on vs scheduled, the biggest line item |
| **Security** | PII, encryption, access control, network, audit |
| **Monitoring** | freshness, volume, quality, lag, SLOs, who gets paged |
[project/design_review.py](project/design_review.py) checks a written design for these (plus a diagram, numbers, trade-offs and backfill). It can't tell you a design is good, but it reliably catches what you forgot.

## 3. Clarifying questions that change the design
- **Who uses the output, and for what?** A finance report (exact, daily) and a live ops screen (approximate, seconds) are different systems.
- **How fresh?** Sub-second → streaming + real-time store. Minutes → micro-batch. Hours → batch. Each step down halves the cost and complexity.
- **How correct?** Can numbers be restated later? Must they match another system?
- **How big, and how spiky?** Average vs peak, growth over 2 years.
- **What exists already?** Cloud, warehouse, team skills, compliance rules.
- **Retention and history?** Keep raw forever? Need point-in-time history (SCD2)?
Write the answers as a short requirements list on the board. Interviewers often leave things vague on purpose to see if you ask.

## 4. The generic picture
```
sources -> ingestion -> raw/bronze (immutable, replayable) -> processing -> silver (clean, conformed)
        -> gold / serving (marts, aggregates, features, APIs) -> consumers
        + orchestration, quality checks between layers, catalog/lineage, monitoring, security everywhere
```
Almost every answer is a specialisation of this. Two rules hold in all of them:
1. **Keep the raw data, immutable and replayable.** It's your backfill, your audit trail, your way out of every bug.
2. **Make every write idempotent.** Retries are normal; duplicates are bugs.

## 5. Talking about trade-offs
Use the pattern *"I'd pick X because of requirement R; the cost is C; if R changed to R', I'd switch to Y."*
> "I'd use micro-batch Spark Structured Streaming because a 1-minute freshness target is enough and the team knows Spark. The cost is a minimum latency of a few seconds. If we needed sub-second fraud decisions, I'd move the scoring path to Flink or an in-memory service."
Never present one option as perfect. Name at least one alternative for each major choice.

## 6. Follow-ups you should expect
- "Traffic grows 10×. What breaks first?" (partitions, small files, a single-node component, cost)
- "A source sends bad data for 3 hours. What happens?" (quality gates, quarantine, backfill)
- "How do you deploy a change without downtime?" (Ch 19: blue/green tables, versioned jobs)
- "The job is late. How do you find out, and who do you tell?" (Ch 20: freshness monitors, SLOs)
- "How much does it cost per month?" (lesson 02 numbers, then compute)

## 7. Common mistakes
- Jumping to technology names before requirements.
- No numbers at all, or numbers without units.
- Streaming everything because it sounds modern.
- Forgetting the consumer: how will anyone query the result?
- Ignoring failures and backfills until asked.
- Talking for 10 minutes without checking in. Ask "Should I go deeper on ingestion or on serving?"

## Check yourself
1. List the five phases with timings for a 45-minute round.
2. Recite the 8 points.
3. Which two clarifying questions change the design the most?
4. Phrase a trade-off for "Delta Lake vs a cloud warehouse" using the X/R/C/Y pattern.

---

**Next:** [02: Back-of-the-Envelope Capacity Estimation](02-capacity-estimation.md)

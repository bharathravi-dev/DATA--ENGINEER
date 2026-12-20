# 04 · Explaining Trade-offs to Non-technical People ⭐⭐

> Lab: [lab_04_explain_tradeoffs.py](project/labs/lab_04_explain_tradeoffs.py) · output: [results](project/results/labs/lab_04_explain_tradeoffs.txt) · tool: [plain_language.py](project/tools/plain_language.py)

The people who approve budgets and priorities rarely know what Kafka is, and they shouldn't need to. If they can't follow your reasoning, they will decide on trust or on someone else's simpler story.

## 1. Same decision, two audiences

```
for engineers  words= 56  sentences=1  words/sentence= 56.0  reading ease= -16.2  jargon=12
for the CFO    words= 62  sentences=5  words/sentence= 12.4  reading ease=  72.8  jargon=0
```

The engineer version is correct, but it's one 56-word sentence with 12 jargon terms. The CFO version:

> Finance needs exact revenue by 7 every morning. A nightly job gives exactly that, for about 210 dollars a month. A live version would cost about 1,300 dollars a month and take four more weeks, and nobody in Finance needs numbers during the day. If that changes, we can add the live version later on top of the same data. We recommend the nightly job.

It leads with **their need**, gives **two numbers they care about** (money and time), names **what they give up**, says the choice is **reversible**, and **recommends**.

## 2. A structure that works

1. **The goal in their words:** "Finance needs exact revenue by 7 am."
2. **The options**, two or three, each with what you get and what it costs (money, time, risk).
3. **The recommendation** and the one main reason.
4. **What would change the recommendation:** "If you need numbers during the day..."
5. **The ask:** approve, choose, or note.

## 3. Translate the columns, not just the words

Engineering columns (freshness, consistency, effort, operational risk) become business columns:

```
option             numbers ready    right to the rupee?     per month  time to build  risk
Nightly batch      every 7 am       yes                       210 USD        6 weeks  low
Live streaming     within minutes   yes, by next morning    1,300 USD       10 weeks  higher
Keep spreadsheets  once a month     no                              0         1 week  people risk
```

Keep the engineering table in the design doc's appendix for reviewers.

## 4. Techniques
- **Analogies, carefully:** "Batch is the morning newspaper; streaming is a live TV feed. You pay for the TV crew all day."
- **Numbers with a comparison:** "about one engineer-day per month", not "1,300 USD".
- **Show the risk as a story:** "If the settlement file is late, revenue still publishes at 7, marked unreconciled."
- **Plain words:** the tool's jargon list maps "idempotent" to "safe to re-run", "latency" to "delay", "egress" to "data transfer fees".
- **Answer the question asked.** If the CFO asks "will it be ready for the board meeting?", the answer is yes or no plus one sentence.

## 5. Readability as a check
The lab computes Flesch reading ease: 60 or more is plain English; below 30 reads like an academic paper. Use it to compare drafts. A good score doesn't prove a clear argument, but a terrible score proves an unclear one.

## Interview angle
"How would you explain this design to a non-technical executive?" Lead with their goal, give two or three options with money, time and risk, recommend one with the main reason, say what would change your mind, and avoid jargon. Then show the one-line version.

---

**Next:** [05 · Estimating Effort and Planning a Phased Delivery Roadmap](05-estimation-and-phased-roadmaps.md)

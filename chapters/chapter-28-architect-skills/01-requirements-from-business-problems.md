# 01 · Turning a Business Problem into Requirements ⭐⭐

> Lab: [lab_01_requirements.py](project/labs/lab_01_requirements.py) · output: [results](project/results/labs/lab_01_requirements.txt) · tool: [requirements_lint.py](project/tools/requirements_lint.py)

Every bad architecture starts with an unclear requirement. "We need a real-time dashboard" can mean a sub-second system costing 20× more, or a page refreshed every 5 minutes. The architect's first job is to find out which, before drawing a single box.

## 1. The five questions

| Question | Ask | Example answer |
|---|---|---|
| **Who** uses it? | Role, how many, which tool, which hours | 40 city ops managers, ops dashboard, 07:00–02:00 |
| **How fresh?** | How old may the newest data be when read? Which percentile? What if late? | p95 < 2 min; stale banner above 5 min |
| **How correct?** | Tolerance, source of truth, late and wrong data | Within 1% of the orders DB at day end |
| **How big?** | Now and in 2 years; retention | 1M → 10M orders/day; 30 days hot, 2 years Gold |
| **What budget?** | Per month or per unit | < 1,500 USD/month; cost per 1,000 orders flat |

Every answer needs a **number and a unit**. A requirement without a number can't be designed for, tested or argued about.

## 2. Vague words and what to ask instead

The lab's linter flags them:

```
city-ops-v0: 7 problems
  [no number] users: 'city ops' has no number. Who uses it, and how many?
  [missing] freshness: How old may the newest data be when it is read?
  [vague] 'real-time': Ask: within how many seconds or minutes, at which percentile, and what happens if late?
finance-v0: 8 problems
  [vague] 'accurate': Ask: what tolerance, against which source of truth?
  [vague] 'asap': Ask: what date, and what happens if it slips?
  [vague] 'all data': Ask: which sources, fields and history are actually needed?
```

After a 30-minute interview, `city-ops-v1` and `finance-v1` pass. Read both in [foodrun_requirements.yaml](project/models/foodrun_requirements.yaml).

## 3. Running the requirements interview
- **Start from the decision, not the data.** "What will you do differently when you see this number?" City ops moves riders between zones; that is why 2 minutes matters and 2 seconds doesn't.
- **Ask for the cost of being wrong or late.** Finance: a wrong number in the CFO deck. City ops: a queue that builds for 10 minutes. These set correctness and freshness.
- **Offer choices with prices.** "Every 5 minutes for about 300 dollars a month, or every second for about 6,000." People pick sensible targets when they see the cost.
- **Separate must-have from nice-to-have**, and write down what's out of scope (non-goals).
- **Write it back** in one paragraph and get a "yes, that's it" in writing.

## 4. From requirements to design numbers

Requirements become the numbers the design needs (lab section 2):

```
order events: 1,000,000/day x 3 events/order = 35/s average, 139/s at dinner peak (x4)
in 2 years (10M/day): 1,389/s peak -> size partitions for this now
freshness budget for p95 < 2 minutes: ingest 15 + trigger 30 + processing 20 + commit 10 + cache 30 = 105 s (margin 15 s)
```

"Real-time" became "2 minutes p95", and that one number picks the design: a 1-minute micro-batch stream, not a sub-second system nobody asked for.

## Interview angle
"The business wants a real-time dashboard. What do you do?" Ask who uses it and for which decision, how fresh (with a percentile), how correct, how big, and what budget, with numbers. Offer options with prices. Write it back, then size it.

---

**Next:** [02 · Clear Diagrams: the C4 Model and Data-flow Diagrams](02-c4-and-data-flow-diagrams.md)

# 12 · Solutions

> Checked solutions (✅) are in [solutions/solutions.py](project/solutions/solutions.py): run `python solutions/solutions.py` from `project/`. Output from 2026-12-15: [results/solutions.txt](project/results/solutions.txt). For writing exercises there is no single right answer; these are examples.

**1.** No fixed answer. Good v1s name a decision the report drives ("I reorder stock when..."), and that decision sets freshness and correctness.

**2. ✅** The ETA team (4 data scientists; the ETA service reads features 200 times/s at peak). Online features at most 5 minutes old (p95), training snapshots daily by 04:00. Training and online computed by the same code, drift under 2%/day. 10M feature rows/day now, 100M in 2 years, 13 months history. Under 900 USD/month. Every dimension has a number, and "scalable" and "highly available" are gone.

**3.** (a) Which settlement file version wins when the gateway re-sends? (b) Are refunds dated by refund date or original order date for revenue? (c) Who signs off a non-zero difference, and by when? Each one changes the logic or the process.

**4. ✅** 300 × 0.8 − (15 + 40 + 10 + 60) = 115 s. Use 60–90 s, which keeps the rest as margin for slow batches.

**5.** Check with `diagrams.check` until it returns nothing; every flow labelled with protocol, classification and volume.

**6. ✅** Collect every flow's `to`; any person not in it is flagged. Adding a "Marketing" person with no flows triggers it.

**7.** You need to add: Goals, Non-goals, Decision, Cost, Risks and Open questions; numeric requirements; at least two options (nightly batch is the obvious second); and a phased rollout. You need to remove the vague words and cut the summary under 120 words. Most of the scope (feature store, vector DB) moves to Non-goals.

**8. ✅** Find the Non-goals section and count lines starting with `- `. The finance doc has two; a single bullet fails.

**9.** "City ops sees orders and riders per zone within 2 minutes, which is what they need to move riders before queues build. A system updating every second would cost much more and add night-time support work for no benefit they asked for. We chose the 2-minute version. If a future need, like fraud checks, needs seconds, we'll decide that separately."

**10. ✅** "Changes in the orders app reach the city ops screen in under two minutes, 95 times out of 100. If a job fails, we can run it again without counting anything twice." Reading ease goes from about 8 to 73, and jargon terms from 9 to 0.

**11.** No fixed answer. Check that it covers all five parts, especially "what would change my mind".

**12. ✅** PERT = (6 + 40 + 20)/6 = 11.0 days, sd ≈ 2.3; triangular mean = 12.0. Both are above 10 because the pessimistic tail (20) is further from the likely value than the optimistic one (6).

**13. ✅** 42 working days (36 with 3 engineers; the critical path, 31, is the floor from 4 engineers).

**14.** "Most likely we finish by 14 March; I'm confident about 28 March, and I'll commit to that date. The main risk is the network approvals; if they come in week 1, the earlier date is realistic."

**15. ✅** Pattern `\.collect\(\)`, severity major: "collect() pulls the whole DataFrame to the driver; at 1M+ rows it runs out of memory. Aggregate or write in Spark instead."

**16.** No fixed answer. Check the order (blocking first), the questions, and that nits are grouped.

**17. ✅** 70 − 41 committed = 29; minus R6 (0.5), R3 (4) and R1 (6) leaves 18.5 days. The 3-day R2 alternative fits. R5 (30 days) still doesn't.

**18.** "Thanks: I see the goal: restaurants want to see their own order trends, which helps the partnership. We can't give direct access to the orders table: it contains customer phone numbers and other restaurants' data, which our privacy policy and contracts don't allow. Instead, we can publish a per-restaurant trends view in the partner portal (orders, revenue, peak hours, no customer data) in about 3 weeks. If that's urgent ahead of the city ops dashboard, let's ask the COO together."

**19. ✅** Stream compute 2,304 and Kafka 907 USD → 30% off both saves about 963. That's 5,977 → 5,013 USD/month, and 0.0199 → 0.0167 USD per 1,000 orders. Reserved capacity only makes sense for the 24×7 parts. The warehouse auto-stops, so reserving it would waste money.

**20.** No fixed answer. A strong critique says what the reference is good for, lists what it leaves open (requirements, cost, failure, ownership, exit), and proposes concrete changes for FoodRun.

---

**Next:** [13 · Interview Questions: Architect Skills Beyond Technology](13-interview-questions.md)

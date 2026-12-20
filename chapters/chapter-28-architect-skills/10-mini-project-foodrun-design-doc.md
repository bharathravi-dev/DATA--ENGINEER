# 10 · Mini Project: FoodRun's Data Platform Design Doc, 1,000 to 10 Million Orders a Day ⭐⭐⭐

> Code: [mini_project.py](project/mini_project.py) · output: [foodrun_design_doc.md](project/results/foodrun_design_doc.md), [foodrun_diagrams.md](project/results/foodrun_diagrams.md), [run log](project/results/mini_project.txt)

This is step 2 of the roadmap's architect practice ladder, and the capstone of the course: a design doc for FoodRun's data platform across four scales, with a cost estimate. It uses every tool from this chapter.

## What the script does
1. Checks the inputs: requirements lint (lesson 01) and the diagram model (lesson 02); renders the diagrams.
2. Costs the platform at four scales with [cost_model.py](project/tools/cost_model.py):

```
     1,000 orders/day       110 USD/month   3.667 USD per 1,000 orders  raw 0.02 GB/day
   100,000 orders/day       533 USD/month   0.178 USD per 1,000 orders  raw 1.52 GB/day
 1,000,000 orders/day     2,187 USD/month   0.073 USD per 1,000 orders  raw 15.25 GB/day
10,000,000 orders/day     5,977 USD/month   0.020 USD per 1,000 orders  raw 152.50 GB/day
```

3. Simulates the roadmap for a team of 3 (lesson 05).
4. Writes the doc. Every number in it comes from code.
5. Checks the doc with the design-doc linter (lesson 03) and its summary with the plain-language check (lesson 04). It exits 1 if either fails. On its first run it failed: a risk row said "all data for everyone", a vague phrase the linter flags.

## What the design says
- **Architecture changes with scale, step by step.** At 1k/day it's Postgres plus nightly SQL, with no lake and no Kafka. At 100k/day a managed lakehouse with nightly dbt. At 1M/day it adds CDC, Kafka and a 1-minute stream for city ops. At 10M/day it adds partitions, autoscaling, reserved capacity and a platform team. Building the 10M design at 1k would cost about 50× more (5,977 vs 110 USD a month) for nothing.
- **Unit cost falls** from 3.67 to 0.02 USD per 1,000 orders. Fixed costs (warehouse, brokers) spread over more orders.
- **The warehouse dominates at 100k and 1M; streaming dominates at 10M.** That tells you where to optimise first: auto-stop and sizing for the warehouse, reserved capacity for streams (exercise 19).
- **Salaries aren't in the table** and are the biggest cost at every scale. Say so in the doc, as it does.

## Your tasks
1. Run it and read the doc as the CFO would, then as the security officer would. What would each ask first?
2. **Cut it to one page.** The generated doc is about two printed pages because of its tables. Keep the summary, requirements, the decision and the cost row for today's scale; move the rest to an appendix.
3. Replace the placeholder prices in `cost_model.py` with your cloud's current list prices (⚠️ VERIFY on the provider's pricing page), and re-run. Which conclusion changes?
4. Add a fifth tier, 50M orders/day. What breaks first in the architecture? (Look at Kafka partitions and the SQL warehouse.)
5. Write ADR 0001 (lakehouse over warehouse-only) to go with the ADR 0002 that lab 08 wrote.
6. Present the summary aloud in 2 minutes to someone non-technical. Note every question they ask; each one is a gap in the doc.

## Check yourself
- Can you defend each number in the doc by pointing at the code or assumption behind it?
- Which option would you choose if Finance were the only user? (Option C, warehouse only, at ~1,157 USD.) What would make you change it?

---

**Next:** [11 · Exercises](11-exercises.md)

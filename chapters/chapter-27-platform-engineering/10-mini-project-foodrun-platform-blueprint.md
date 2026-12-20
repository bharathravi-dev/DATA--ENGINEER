# 10 · Mini Project: The FoodRun Data Platform Blueprint ⭐⭐⭐

> Code: [mini_project.py](project/mini_project.py) · output: [platform_report.md](project/results/platform_report.md), [run log](project/results/mini_project.txt)

You are the platform lead. Three domain teams want to publish data products this week. Use the platform you built in lessons 01–08 to onboard them, find what blocks production, and write a one-page report for the steering meeting.

## What the script does

| Step | Uses | Result |
|---|---|---|
| 1. Scaffold `orders.placed-orders` (SQLite, incremental), `riders.shifts` (JSONL), `restaurants.directory` (CSV) | `platform_kit.cli new` (lesson 01) | 3 products, each with descriptor, SQL, tests, CI, infra, runbook |
| 2. Run each one | `engine.run` | Bronze + Silver Delta tables, data checks |
| 3. Production-readiness review | `cli.ready` | 11 checks per product |
| 4. Infrastructure policy gate | `policies.deny` on `infra/products/plan.json` (lesson 03) | pass or deny per module |
| 5. Catalog registration | descriptors + lineage (lesson 05) | `work/mini/catalog.json` |
| 6. Report | | `results/platform_report.md` |

## Expected result

```
orders.placed-orders   rows= 2000  data checks=pass   ready 11/11
riders.shifts          rows=  900  data checks=pass   ready 9/11  missing: description written (no TODO), version >= 1.0.0 for prod
restaurants.directory  rows=  200  data checks=pass   ready 11/11

module.marketing_exports     DENY 6 violations
module.orders_delivered      PASS
module.riders_shifts         PASS
```

**2 of 3 products are production-ready.** The riders team only owes a description and a 1.0.0 release; every technical item already passes because the golden path generated it. `python mini_project.py --strict` exits 1, which is what CI would do.

## Your tasks
1. Run it and read [platform_report.md](project/results/platform_report.md). Could a non-engineer understand the first two lines?
2. Fix the riders product (edit its `product.yaml` under `work/mini/products/`) and re-run `cli.ready` on it until it passes.
3. Add a fourth product, `payments.settlements`, from a CSV you generate. Classify it `restricted`. What does the readiness review require that it didn't for the others? (Hint: nothing yet. Add a readiness item: restricted products need a named data owner who isn't the team itself.)
4. Add a section to the report: "time to production-ready" per product, using the timestamps of the scaffold and the first passing review.
5. Write a half-page note to the steering group: what the platform team should build next quarter, based on what blocked teams in this run.

## Check yourself
- Why does `riders.shifts` use `shift_id` as the key and not `rider_id`? (Try `rider_id`: the Silver dedupe silently keeps one shift per rider. That is why the key is declared in the descriptor and checked.)
- Which failures in the report could a machine fix, and which need a person?

---

**Next:** [11 · Exercises](11-exercises.md)

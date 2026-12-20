# 12 · Mini Project: FoodRun Architecture Decision Pack ⭐⭐

> Code: [mini_project.py](project/mini_project.py) · output: [results/decision_pack.md](project/results/decision_pack.md)

## The brief

FoodRun's CTO has called an architecture review. You present the platform's four big decisions. The review board doesn't want slides. It wants a **pack** that answers four questions:
1. Was each decision scored against agreed criteria, and is the result robust?
2. Is each decision recorded in an ADR that agrees with its scoring?
3. Which data products are blocked by governance, and why?
4. Is the next risky change (the orders contract v2) handled safely?

## What's provided

| Input | Folder |
|---|---|
| 4 decision matrices (table format, stream engine, ingestion, real-time store) | `project/decisions/` |
| 4 ADRs | `project/adrs/` |
| 4 data product descriptors | `project/products/` |
| 3 versions of the orders contract | `project/contracts/` |

## The consistency rules the pack enforces

- A **robust** winner must be recorded in an **Accepted** ADR whose Decision names that winner.
- A **non-robust** result must stay **Proposed** until the disputed criterion is measured.
- Every ADR passes the linter.
- The contract change passes the producer gate **only** as a major version.

## Run it

```bash
cd project && source .venv/bin/activate
python mini_project.py            # exit code 0 = the pack is consistent
```

Output (2026-12-15):

```
| Decision | Winner | Score | Robust? | ADR | ADR status | Consistent? |
| Build or buy ingestion ...           | Self-hosted open-source connectors | 3.81 | yes              | 0003 | Accepted | yes |
| What serves the restaurant-partner.. | Apache Pinot                       | 4.17 | no: concurrency  | 0004 | Proposed | yes |
| Which engine for FoodRun's live ...  | Spark Structured Streaming         | 4.00 | yes              | 0002 | Accepted | yes |
| Which open table format ...          | Delta Lake                         | 4.60 | yes              | 0001 | Accepted | yes |

findings: 1 data product(s) blocked by governance: ['payments.settlements']
consistency: PASS
```

The full pack, with score tables, lint output and governance findings, is written to `results/decision_pack.md`.

## Your tasks

1. **Break it on purpose.** Change ADR 0004's status to `Accepted`. Rerun: the pack fails, because a non-robust decision was accepted without measurement. Put it back.
2. **Change the context.** FoodRun's finance team now runs 40% of queries from Snowflake. Raise `multi_engine_reads` to weight 5 in `table_format.yaml`. Does Delta still win? Is it robust? If the winner changes, write ADR 0005 superseding 0001, with `python adr.py new ...` and `python adr.py supersede 1 5`.
3. **Add a fifth decision:** warehouse vs lakehouse for Gold serving (exercise 11). Write the YAML, run `decide.py`, write the ADR, rerun the pack.
4. **Unblock payments.** Fix `products/payments.settlements.yaml` until the governance section shows no blocked products (lab 03 shows the fixes). Note that the cycle needs a change in `marketing.campaign_costs` too.
5. **Present it.** In 5 minutes, explain to a non-technical friend why ADR 0004 is still Proposed. If you can explain "the score was too close to trust, so we're measuring the one thing we disagree about", you have the core architect skill of this chapter.

## Done when

- [ ] `python mini_project.py` exits 0 after tasks 2–4.
- [ ] `python adr.py lint` passes and `adrs/README.md` is regenerated with `python adr.py index`.
- [ ] You can explain each ADR's "Negative" section without reading it.

---

**Next:** [13 · Exercises](13-exercises.md)

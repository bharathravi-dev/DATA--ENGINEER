# 08 · Architecture Decision Records (ADRs) ⭐⭐

> Lab: [lab_08_adr_workflow.py](project/labs/lab_08_adr_workflow.py) · tool: [adr.py](project/adr.py) · examples: [project/adrs/](project/adrs/README.md) · scoring: [decide.py](project/decide.py)

## 1. What an ADR is

An ADR is a short Markdown file, kept in Git next to the code, that records **one** significant decision: the context, the options, what was decided and what it costs. The format comes from Michael Nygard (2011). Teams keep them because the most common question about a system is "why on earth is it like this?", and the people who knew have often left.

```
# ADR 0001: Use Delta Lake as the table format
- Status: Accepted
- Date: 2026-12-15
- Deciders: data platform team, analytics engineering lead

## Context              <- the forces: requirements, constraints, team, budget, deadlines
## Options considered   <- at least two, each with its main pro and con
## Decision             <- "We will use X because <the one or two reasons that decided it>"
## Consequences
### Positive
### Negative            <- every choice has a cost; write it down, with a review trigger
```

Read the four FoodRun ADRs in [project/adrs/](project/adrs/README.md). Each one links to the decision matrix behind it.

## 2. What makes an ADR good

| Good | Bad |
|---|---|
| Context states numbers (volume, latency, team size, budget) | "We need streaming." |
| Real alternatives, fairly described | One option, or straw men |
| The decision names the deciding reasons | "Industry standard." |
| Negative consequences and a **review trigger** ("revisit if more than 30% of queries come from non-Databricks engines") | Only positives |
| One decision per ADR | A design doc pretending to be an ADR |
| Immutable once accepted; superseded, not edited | Silently rewritten |

`adr.py lint` enforces the mechanical part. Lab 08 shows it catching a rushed ADR:

```
FAIL 0006-use-kafka.md
     - date must be YYYY-MM-DD
     - list at least two options (a decision with one option is not a decision)
     - consequences need a '### Negative' list: every choice has a cost
```

## 3. Lifecycle

```
Proposed ──► Accepted ──► Superseded by ADR-NNNN
    │            └──────► Deprecated (no longer relevant, nothing replaces it)
    └──► Rejected (keep it! it records why we did NOT do something)
```

In lab 08, production shows the fraud rule's p99 at 9 s, which breaks ADR 0002's review trigger. A new ADR 0005 restates the streaming decision with Flink for fraud, and `adr.py supersede 2 5` links the two:

```
ADR 0002 status now: Superseded by ADR-0005
ADR 0005 header: - Supersedes: ADR-0002
```

Never edit an accepted ADR's decision. The history ("we tried Spark first, and here is why we moved") is the value.

## 4. Scoring options without fooling yourself

A weighted decision matrix (`decide.py`) forces you to:
1. **Agree on criteria and weights first**, with stakeholders, before anyone scores options.
2. Mark **hard minimums**. An option that fails one is out, whatever its total (the lakehouse SQL warehouse in `realtime_store.yaml`).
3. **Check robustness.** If moving one weight by ±30% changes the winner, the matrix hasn't decided anything. It has found the criterion you actually disagree about. Go and measure that criterion (ADR 0004's load test).

The score is input to the ADR, not the decision itself. The ADR's "because" sentence should name the one or two criteria that really decided it.

## 5. Where ADRs live and who writes them

- In the repository they describe (`docs/adr/` or `adrs/`), reviewed in pull requests like code.
- Anyone can write one, usually the engineer closest to the problem. Architects review, coach and make sure cross-team decisions get one.
- A platform-wide decision (table format, cloud, catalog) goes in a central architecture repo and is linked from team repos.
- Ch 28 covers the bigger sibling, the design doc. A design doc often produces several ADRs.

## Interview angle
"How do you document architecture decisions?" Describe ADRs: context, options, decision, consequences (including negatives and a review trigger). They are immutable and superseded rather than edited, live in Git and are reviewed in pull requests. Mention weighted scoring with a robustness check, and give one example where a close score sent you to measure something instead of guessing.

---

**Next:** [09 · Semantic Layer / Metrics Layer](09-semantic-layer.md)

# 08 · Working with Stakeholders, Including Saying "No" with Reasons ⭐⭐

> Lab: [lab_07_stakeholders_saying_no.py](project/labs/lab_07_stakeholders_saying_no.py) · output: [results](project/results/labs/lab_07_stakeholders_saying_no.txt) · requests: [requests.yaml](project/models/requests.yaml)

A platform team that says yes to everything delivers nothing well. A team that says no without reasons loses its budget. The skill is to say yes to the right things and no in a way that keeps trust.

## 1. Map the stakeholders

```
CFO                  power 5  interest 4  -> manage closely: co-design, regular reviews
Head of marketing    power 4  interest 5  -> manage closely
Sales VP             power 4  interest 2  -> keep satisfied: short updates, involve on risks
Security officer     power 5  interest 2  -> keep satisfied
City ops lead        power 3  interest 5  -> keep informed: demos, release notes
Finance analyst      power 1  interest 5  -> keep informed
```

The security officer has little interest until something goes wrong, and can stop a launch. Involve them early (review the data-flow diagram from lesson 02 together) instead of surprising them late.

## 2. Triage against capacity

Requests are scored against what's left after the committed roadmap (19 days this quarter):

```
R6 Finance analyst    yes      small and aligned: do it, don't schedule it
R4 Sales VP           no       it breaks a security or privacy rule as asked
R3 City ops lead      yes      aligned with the roadmap and fits
R1 CFO                yes      aligned with the roadmap and fits
R5 Data science lead  not now  it needs 30 days, 8.5 are left, and it isn't on the roadmap
R2 Head of marketing  not now  it needs 25 days, 8.5 are left, and it isn't on the roadmap
```

There are four answers, not two: **yes**, **yes, if** (something else moves, decided by the requester's leadership), **not now** (with when it could be), and **no** (with why).

## 3. Saying no well

```
R2 'Live campaign dashboard refreshed every second'
   need: know by lunch whether a morning campaign is working
   answer: NOT NOW, because it needs 25 days, 8.5 are left, and it isn't on the roadmap.
   Instead: a campaign dashboard refreshed every 15 minutes from the existing stream (3 days),
   which answers 'is it working by lunch'.
```

The pattern:
1. **Acknowledge the goal.** "You want to know by lunch if a campaign works."
2. **Find the need behind the ask.** "Every second" was a solution; "by lunch" is the need.
3. **Give the reason in their terms:** cost, risk, what else would slip.
4. **Offer an alternative** that meets the real need.
5. **Say who can change the priority:** "If this matters more than city ops' dashboard, let's take it to the CTO together."

R4 (raw table access for partner restaurants) is a hard no because it breaks a privacy rule. Even so, the answer includes the alternative: a restaurant-scoped, aggregated data product with no PII.

## 4. Habits that build trust
- **Publish the roadmap and the intake process,** so priorities aren't negotiated in corridors.
- **Show the trade-off, not just the refusal:** "yes to this means no to that."
- **Keep small, aligned requests fast,** so the team isn't seen as a blocker.
- **Follow up on every "not now"** at the next planning cycle.
- **Put disagreements in writing** (decision memo or ADR) and escalate together, not around each other.

## Interview angle
"A senior leader demands something that doesn't fit your roadmap. What do you do?" Find the need behind the ask, show the cost and what would slip, offer an alternative that meets the need, and if it is still contested, take the trade-off to whoever owns the priority, together. Say no firmly when it breaks a security or privacy rule.

---

**Next:** [09 · The Architect Practice Ladder](09-architect-practice-ladder.md)

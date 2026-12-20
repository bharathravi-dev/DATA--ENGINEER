# 02: Levels and What Each One Is Expected to Show

> The same question is graded differently by level. "Design a pipeline" from a junior should work; from a senior it should survive failures and growth; from a staff engineer it should fit the company's platform and budget. Know your target level and answer at that level.

---

## 1. The ladder (titles vary; the expectations don't)
| Level | Typical titles | Years (rough) | Scope |
|---|---|---|---|
| L1 | Data Engineer I, Associate DE, Analyst → DE | 0–2 | Tasks inside one pipeline |
| L2 | Data Engineer II, DE | 2–5 | Owns pipelines end to end |
| L3 | Senior DE | 5–8 | Owns a domain; designs systems; mentors |
| L4 | Staff / Lead DE | 8–12 | Several teams; platform decisions; standards |
| L5 | Principal DE / Data Architect | 10+ | Company-wide architecture, strategy, cost |

Company titles differ: "SDE II (Data)", "Data Engineer 3", "Senior Associate", "Lead". Ask the recruiter which level the role maps to and what the next level up is.

## 2. What each round expects by level
| Round | L1–L2 | L3 Senior | L4–L5 Staff+ |
|---|---|---|---|
| SQL | Correct joins, aggregates, windows | Plus performance, idempotent MERGE, explains plans | Rarely a full round; quick check |
| Coding | Clean Python, basic tests | Edge cases, memory at scale, testable design | Code review instead of writing |
| Modeling | Star schema, SCD1/2 | Grain debates, SCD choice, late facts, conformed dims | Enterprise model, data contracts, ownership |
| System design | Maybe skipped | Full 45–60 min design with numbers | Multi-system, org and cost trade-offs, migration plan |
| Behavioral | Learning, teamwork | Ownership, conflict, mentoring, a failure | Influence without authority, strategy, saying no |

## 3. Signals that move you up a level in the debrief
- **L2 → L3:** you raised failure modes yourself (late data, reruns, schema drift) and quantified the design.
- **L3 → L4:** you talked about **other teams**: who consumes this, the contract, how to migrate them, who's on call.
- **L4 → L5:** you connected the design to **money and risk**: cost per order, build vs buy, what you'd stop doing.

## 4. Down-levelling: why it happens and how to avoid it
| Reason | Fix |
|---|---|
| Design answer had no numbers | Always estimate volume, storage and cost (Ch 22 lesson 02) |
| Stories were all "we" | Rewrite stories with your decisions (Ch 24 lesson 08) |
| No mentoring or cross-team stories | Prepare 2 (Ch 28 lessons 06–08) |
| Couldn't go deep on your own project | Prepare the 10-minute version (Ch 24 lesson 10) |

If you're offered a lower level, ask which signal was missing. Sometimes a re-interview for that one round is possible, or the level is fixed with a 6–12 month review.

## 5. Map your stories to your target level
Fill this table before your loop; [project/mock/mock_loop.py](project/mock/mock_loop.py) `--level` picks harder questions for senior and staff.

| Signal | My story or example | Numbers I can quote |
|---|---|---|
| Owned a pipeline end to end | | |
| Fixed a production incident | | |
| Made a design trade-off | | |
| Mentored or unblocked someone | | |
| Disagreed and changed a decision | | |
| Saved cost or time | | |

## Check yourself
1. What extra does a senior design answer contain compared with an L2 answer?
2. Name one reason candidates get down-levelled and its fix.
3. What should you ask a recruiter about levels?

---

**Next:** [03: Product and Big-Tech Company Loops](03-product-company-loops.md)

# 08: Take-Home Assignments

> About a quarter of companies send a take-home: "here's some messy data, build a pipeline, 4 hours". It's the round where your *working habits* show. A reviewer spends 20–30 minutes on it. They open the README, run it, read the tests, then skim the code. Make those 30 minutes easy.

**Code:** [project/takehome/template/](project/takehome/template/) is a complete example submission (DuckDB, 6 tests, quarantine, IST day boundaries, rerun-safe). [project/takehome/grade_takehome.py](project/takehome/grade_takehome.py) scores any submission against the checklist below. The template scores 100/100; [bad_example/](project/takehome/bad_example/) scores 0.

---

## 1. What reviewers look at, in order
| Order | They check | Fail signal |
|---|---|---|
| 1 | README: can I understand and run it in 2 minutes? | No run instructions; no assumptions |
| 2 | Does `make run` / one command work? | Missing deps, hard-coded paths |
| 3 | Tests: are the tricky cases covered? | No tests, or only "happy path" |
| 4 | Correctness on traps they planted | Duplicates, nulls, timezones, late files |
| 5 | Code: clear steps, names, small functions | One 300-line script |
| 6 | Trade-offs and "what next" | Silent about scale or limitations |

## 2. Traps companies plant (the template handles all of them)
| Trap | In the template's sample data | Handling |
|---|---|---|
| Same record in two files | Order 4 appears twice | Keep one row (dedupe on key) |
| Updates | Order 1 changes from 250 to 275 | Latest `updated_at` wins |
| Bad values | Negative and missing amounts | Quarantine with a reason |
| Unparseable timestamp | `not-a-time` | Quarantine `bad_timestamp` |
| Timezone boundary | 19:00 UTC = 00:30 IST next day | Convert before taking the date |
| Unknown dimension key | Restaurant 99 | Keep, label `UNKNOWN`, count it |
| Rerun | — | Full rebuild in one transaction; a test runs it twice |

## 3. The README skeleton (copy it)
`Problem · Assumptions · How to run · Design (diagram) · Data quality · Sample output · Trade-offs · What I'd do next`

The grader checks for these headings because reviewers do. **Assumptions** is the most important: the prompt is always vague on purpose, and writing "I assumed X because Y" turns a vague prompt into a clear answer.

## 4. Time plan for a 4-hour take-home
| Time | Do |
|---|---|
| 0:00–0:20 | Read, explore the data (`SUMMARIZE` in DuckDB), list traps and assumptions |
| 0:20–0:40 | Skeleton: README headings, Makefile, folder layout, first failing test |
| 0:40–2:30 | Pipeline in small steps, a test per trap |
| 2:30–3:15 | Rerun test, logging, row-count reconciliation (raw = clean + quarantined + duplicates) |
| 3:15–3:45 | README: design, trade-offs, what next, sample output |
| 3:45–4:00 | Fresh clone, follow your own README from scratch, run the grader |

## 5. Scope: don't over-engineer
- **Do:** one engine (DuckDB or pandas or local Spark), tests, clear README.
- **Don't:** Kafka + Airflow + Kubernetes for a 10 MB CSV. Mention them in "What I'd do next" instead.
- If the prompt says "production-ready", that means tests, logging, config, idempotency and docs. It doesn't mean a cluster.

## 6. Run the grader on your own work
```bash
cd project
python takehome/grade_takehome.py takehome/template      # 100/100
python takehome/grade_takehome.py /path/to/your/solution
```
It checks README sections, tests written and passing, pinned dependencies, hard-coded secrets, rerun safety, quarantine handling, logging, sample output and `.gitignore`. It can't judge design quality: ask a friend to review against section 1.

## 7. The follow-up call
Many companies discuss the take-home in the next round. Expect: "Walk me through it", "What if the data were 1 TB?", "What would you change?", "Why DuckDB?" Prepare a 3-minute walkthrough and the scale-up answer: partitioned storage, incremental `MERGE`, Spark or a warehouse, an orchestrator, data quality alerts.

## Check yourself
1. What does a reviewer read first, and what must it contain?
2. Name four traps commonly planted in take-home data.
3. How do you prove your pipeline is rerun-safe?

---

**Next:** [09: AI-Assisted Interview Rounds](09-ai-assisted-rounds.md)

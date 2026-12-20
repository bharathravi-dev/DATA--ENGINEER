# 13: Revision Plans: 30, 14 and 7 Days

> Most people get an interview date and then panic-read everything. Pick the plan that matches the time you have, and follow it. Each plan points to things you've already studied. These plans are for revision, not first-time learning.

---

## 30 days (an interview is likely in the next month)
| Week | Mon–Fri (1.5–2 h/day) | Weekend (4 h) |
|---|---|---|
| 1 | SQL: Ch 1 lesson 15 patterns + lesson 05 here (P01–P10) | 10 SQL problems timed + Ch 1 interview Qs |
| 2 | Python + PySpark: Ch 24 lesson 06, lesson 07 here, Ch 9 interview Qs | Modeling: 2 schemas out loud (Ch 4 lesson 16) |
| 3 | Spark tuning, Delta, streaming, Airflow: cheat sheets (lesson 11) + interview Qs of Ch 7, 11, 14, 16 | 2 system designs with numbers (Ch 22) |
| 4 | Scenarios (Ch 23), cloud (Ch 18), behavioral stories (Ch 24) | 2 full mock loops (lesson 15) |

## 14 days
| Days | Focus |
|---|---|
| 1–3 | SQL: 21 problems from lesson 05 + Ch 1 lesson 15 |
| 4–5 | PySpark live coding (lesson 07) + Python DE problems (Ch 24 lesson 06) |
| 6 | Modeling: grain, SCD, one case study |
| 7–8 | System design: 2 designs + the framework |
| 9 | Tools on your resume: their chapter's interview questions |
| 10 | Scenarios: Ch 23, all 12 |
| 11 | Behavioral: 8 stories + project pitch, timed |
| 12 | Mock loop 1 |
| 13 | Fix the weakest round; the master index drill for that topic |
| 14 | Mock loop 2, cheat sheets, sleep early |

## 7 days
| Day | Do |
|---|---|
| 1 | 10 SQL problems (lesson 05: P02, P05, P07, P10, P11, P13, P15, P16 + 2 from Ch 1) |
| 2 | 6 PySpark prompts (lesson 07) + 4 Python DE problems |
| 3 | Modeling + 1 system design |
| 4 | Resume tools: 20 random questions from each, using the drill (below) |
| 5 | Scenarios + behavioral stories |
| 6 | Full mock loop, timed |
| 7 | Light: cheat sheets only, prepare questions to ask, rest |

## The drill tool
```bash
cd project
python tools/question_index.py drill 15                       # mixed, all chapters
python tools/question_index.py drill 10 --chapter 11          # Spark tuning only
python tools/question_index.py drill 10 --level 🔴             # advanced only
```
Answer each out loud in under 2 minutes. Mark any you couldn't answer and reread that lesson. The full list is in [12-master-question-index.md](12-master-question-index.md).

## Spaced repetition for missed questions
Keep a file `missed.md`. For each miss write the question, the lesson link and a one-line answer. Review it on day +1, +3, +7. If you answer it correctly on all three, drop it.

## The day of
- 30 minutes before: cheat sheet for the round's topic, your two best stories, and your questions to ask.
- Test your camera, mic, screen sharing and the coding tool's editor.
- Keep water, a pen and paper for estimates and diagrams nearby.
- After each round, write down what was asked. It helps the next round and the next company.

---

**Next:** [14: Offers and Negotiation](14-offers-and-negotiation.md)

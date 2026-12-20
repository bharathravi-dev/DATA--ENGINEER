# Chapter 29: Interview Playbook (Product Analytics SQL, Loops, Take-Homes, Offers)

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md) (Part F: Interview Preparation). Added after the [course gap report](../../COURSE_GAP_REPORT.md).
> Previous: [Chapter 28: Architect Skills](../chapter-28-architect-skills/README.md) · Next: [Chapter 30: BI, Reporting & Dashboards](../chapter-30-bi-reporting-dashboards/README.md)
>
> **Before you start:** Start this before your interviews, after the chapters you plan to talk about (Ch 1, 17, 18, 22 and 24 come up most). Needs Python, DuckDB, pandas, PySpark and pytest; PySpark needs Java 17 or 21. No Docker or cloud.

## Why this chapter matters
- Chapters 1–28 teach the skills. This chapter teaches **how they're tested**: the rounds, how each is scored, and what each kind of company emphasises.
- Product companies ask **product-analytics SQL** (retention, funnels, cohorts, A/B tests) and **metric diagnosis** in most loops. The rest of the course had little of this.
- Take-homes, **AI-assisted rounds**, recruiter screens and offer negotiation decide outcomes too, and they're learnable.

## How this chapter is organised
Lessons 01–04 explain loops by company type and level. 05–09 are hands-on: 21 product-analytics SQL problems (each checked against an independent pandas answer), metric diagnosis, 12 PySpark live-coding prompts with tests, a complete take-home template with an automatic grader, and six flawed "AI answers" to debug. 10–14 cover resume, revision and offers, including a **master index of every interview question in the course** (12). The mini project is a full mock loop generated from that index.

| File | What you'll learn | Time |
|---|---|---|
| [01-how-de-interview-loops-work.md](01-how-de-interview-loops-work.md) ⭐⭐ | Rounds, scoring, the five-step routine | 30 min |
| [02-levels-and-expectations.md](02-levels-and-expectations.md) ⭐ | L1–L5 expectations, down-levelling | 30 min |
| [03-product-company-loops.md](03-product-company-loops.md) ⭐⭐ | Big-tech and product loops, product sense | 45 min |
| [04-services-and-gcc-loops.md](04-services-and-gcc-loops.md) ⭐⭐ | Services, consulting and GCC loops; the project deep-dive | 30 min |
| [05-product-analytics-sql.md](05-product-analytics-sql.md) ⭐⭐⭐ | DAU/MAU, retention, funnels, streaks, attribution, A/B; 21 problems | 3 hrs |
| [06-metric-diagnosis.md](06-metric-diagnosis.md) ⭐⭐ | "Metric dropped, why?", decomposition, mix shift | 45 min |
| [07-pyspark-live-coding.md](07-pyspark-live-coding.md) ⭐⭐ | 12 prompts with tests | 2 hrs |
| [08-take-home-assignments.md](08-take-home-assignments.md) ⭐⭐ | What reviewers check, traps, template, grader | 1 hr + build |
| [09-ai-assisted-rounds.md](09-ai-assisted-rounds.md) ⭐ | Verify loop, six flawed answers | 45 min |
| [10-resume-linkedin-recruiter-screen.md](10-resume-linkedin-recruiter-screen.md) ⭐ | Bullets, ATS, LinkedIn, the screen | 45 min |
| [11-revision-cheat-sheets.md](11-revision-cheat-sheets.md) ⭐⭐ | One screen per topic | 1 hr |
| [12-master-question-index.md](12-master-question-index.md) | Every interview question in the course (generated) | reference |
| [13-revision-plans.md](13-revision-plans.md) ⭐ | 30/14/7-day plans, drill tool | 15 min |
| [14-offers-and-negotiation.md](14-offers-and-negotiation.md) ⭐ | Offer parts, CTC vs fixed, negotiating | 30 min |
| [15-mini-project-full-mock-loop.md](15-mini-project-full-mock-loop.md) ⭐⭐ | **Mini project:** a timed, scored mock loop | 5–6 hrs |
| [16-exercises.md](16-exercises.md) | 20 exercises | |
| [17-solutions.md](17-solutions.md) | Solutions (10 checked by code) | |
| [18-interview-questions.md](18-interview-questions.md) | 35 questions | |
| [19-practice-plan-and-checklist.md](19-practice-plan-and-checklist.md) | 3-week plan and checklist | |

## How to use this chapter
All the code for this chapter is in [project/](project/); its [README](project/README.md) explains each folder.

1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (DuckDB, pandas, PySpark, pytest; PySpark needs Java 17+).
2. `./run_local.sh` makes the data, runs all 40 tests (21 SQL problems checked against pandas plus a z-test check, 12 PySpark prompts, 6 for the grader, mock loop, AI review and question index), the solutions, and regenerates the question index (about 1 minute).
3. Practise: `python analytics/practice.py prompt P05`, write your SQL, then `python analytics/practice.py check P05 my.sql`.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL patterns, the base for lesson 05 | Ch 30: dashboards and metric definitions (lesson 06's "numbers disagree") |
| Ch 4: modeling rounds | Ch 31: the capstone becomes your best interview story |
| Ch 22–24: design, scenarios, DSA and behavioral | |

## Key references
| Resource | Why |
|---|---|
| [DuckDB ASOF join](https://duckdb.org/docs/stable/guides/sql_features/asof_join) | Lesson 05 attribution |
| [Trustworthy Online Controlled Experiments](https://experimentguide.com/), Kohavi, Tang, Xu | The A/B testing reference (SRM, guardrails) |
| [Amazon Leadership Principles](https://www.amazon.jobs/content/en/our-workplace/leadership-principles) | Behavioral prep for any company |
| [What's actually tested in 2026 DE interviews](https://datadriven.io/blog/data-engineering-interview-2026-whats-actually-tested-now) | Loop changes, AI rounds |
| [PySpark window functions](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/window.html) | Lesson 07 |

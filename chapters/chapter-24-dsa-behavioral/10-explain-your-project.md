# 10: "Explain Your Project End to End" (2-Minute and 10-Minute Versions)

> Nearly every interview starts here, and many are decided here. A crisp 2-minute version shows clarity; a 10-minute version with a diagram and numbers shows depth. Prepare both for your main project.

**Template:** [project/behavioral/project_pitch.md](project/behavioral/project_pitch.md)

---

## 1. The 2-minute version
Problem → architecture → one hard part → result with numbers → what's next. The template has a FoodRun example: CDC from Postgres into Kafka, Structured Streaming into Delta bronze/silver, dbt gold marts, Airflow, Asset Bundles + GitHub Actions; the hard part is one of late data, CDC ordering or skew; the result is reconciliation within 0.1% and sub-minute freshness.

## 2. The 10-minute version
| Minute | Cover |
|---|---|
| 0–1 | Problem, users, requirements (freshness, correctness, volume) |
| 1–3 | Architecture diagram from memory |
| 3–5 | Data model: fact grain, SCD2 dimensions |
| 5–7 | Two deep dives with before/after numbers |
| 7–8 | Quality and monitoring |
| 8–9 | Deployment and environments |
| 9–10 | Results, trade-offs you'd revisit, what you learned |

## 3. Making it strong
- **Numbers everywhere:** rows/day, runtime before/after, cost, freshness, test counts. The labs in Ch 7–23 give you real measured numbers for your portfolio projects.
- **Trade-offs:** for every box, one sentence on "why this and not that" (Ch 25).
- **Your part:** say "I" for what you built; if it was a team, say what others did.
- **Honesty:** a course or portfolio project is fine; say so. Never present it as production work at a company.
- **Expect drilling:** "What happens if the job fails halfway?" (Ch 23), "How big was the data?", "How would it scale 10×?" (Ch 22).

## 4. Practise
1. Write both versions in your own words (not the template's).
2. Draw the diagram in under a minute, five times.
3. Record the 2-minute version; cut anything that isn't problem, architecture, hard part, result or next.
4. Ask a friend to interrupt you with "why?" at every box.

---

**Next:** [11: Mini Project: A Mock Interview Loop](11-mini-project-mock-interview-loop.md)

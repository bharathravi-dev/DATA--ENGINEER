# 10: Resume, LinkedIn and the Recruiter Screen

> Ch 12 has a first resume checkpoint. This lesson is the interview-ready version: getting shortlisted, and passing the first 20-minute call that decides whether you reach the technical rounds.

---

## 1. The resume in one page (two at most past 8 years)
| Section | Rule |
|---|---|
| Header | Name, city, phone, email, LinkedIn, GitHub. No photo, age or marital status |
| Summary (3 lines) | Level + years + domain + stack + one result. "Data engineer, 4 yrs, retail. Spark/Databricks, Airflow, AWS. Cut nightly pipeline cost 38%." |
| Skills | Grouped: Languages · Processing · Orchestration · Cloud · Storage/Warehouse · DevOps. Only what you can be questioned on |
| Experience | 4–6 bullets per role, newest first, each **action + what + number** |
| Projects | 1–2, with a GitHub link, if experience is thin or off-stack |
| Certifications | Current ones only (roadmap's Certifications section) |

### Bullet formula
**Verb + what you built/changed + tool + measurable result**
| Weak | Strong |
|---|---|
| Worked on ETL pipelines using Spark | Built an incremental Spark/Delta pipeline for 40M daily orders, cutting runtime from 3 h to 35 min |
| Responsible for data quality | Added 120 dbt and Great Expectations checks that caught 9 bad source loads before they reached Finance dashboards |
| Used Airflow | Migrated 60 cron jobs to Airflow with retries and SLAs; failed-run recovery went from hours to minutes |

No numbers yet? Measure them now: runtime, rows, tables, cost, incidents, users. Estimates are fine if you can explain how you got them.

## 2. ATS and keywords
- Recruiters search for terms like "PySpark", "Databricks", "Snowflake", "Airflow", "dbt", "Kafka", "AWS Glue", "ADF". Use the **job description's exact words** if you have that skill.
- Plain layout: one column, standard headings, a PDF exported from a doc, no text in images or tables.
- One tailored version per role family (Databricks/Azure, AWS, Snowflake/dbt) is enough. Don't rewrite for every application.

## 3. LinkedIn
- Headline: "Data Engineer · Spark, Databricks, Airflow · AWS" (searchable), not "Seeking opportunities".
- About: the resume summary plus 2 more results.
- Featured: the capstone repo and a write-up.
- Turn on "Open to work" (recruiters only), and set roles and locations.
- Post one useful thing every week or two (a fix, a lesson learned, a diagram). It builds inbound recruiter messages over months.

## 4. The recruiter screen (15–30 min)
| They ask | Good answer shape |
|---|---|
| Walk me through your background | 90 seconds: current role, stack, one result, why you're looking |
| Why this company / role? | Something specific: their scale, domain, stack or product |
| What's your notice period? | The truth; mention if negotiable or if a buyout is possible |
| Current and expected compensation? | Lesson 14: give a researched range for the role, or ask for their band first |
| Rate yourself in SQL / PySpark | Honest 7–8 with an example; then expect questions at that level |
| Any other offers or interviews? | Yes/no, truthfully; it can speed up their process |
| Questions for me? | Rounds, team, level, timeline, what success looks like in 6 months |

**Ask at the end:** "Which rounds are in the loop, and what does each focus on? Is there any prep material?" Recruiters want you to pass, and most will tell you.

## 5. Applying: a weekly system
| Channel | Effort | Typical hit rate |
|---|---|---|
| Referral from someone at the company | Medium | Highest |
| Recruiter inbound (LinkedIn) | Low, once the profile is good | High |
| Company careers page | Low | Medium |
| Job boards (Naukri, LinkedIn Easy Apply, Indeed) | Low | Low, high volume |

Track applications in a sheet (company, role, date, stage, next step). Aim for 10–15 good applications a week rather than 100 random ones, and ask for 2 referrals a week.

## Check yourself
1. Rewrite "Worked on Kafka pipelines" with the bullet formula.
2. What do you ask the recruiter about the loop?
3. Why must every skill listed be one you can be questioned on?

---

**Next:** [11: Revision Cheat Sheets (the Night Before)](11-revision-cheat-sheets.md)

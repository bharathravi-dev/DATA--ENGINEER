# 04: IT Services, Consulting and GCC Loops

> Most data engineering jobs in India are at IT services and consulting firms (TCS, Infosys, Wipro, HCLTech, Cognizant, Accenture, Capgemini, Deloitte, EY, KPMG, LTIMindtree) and at **GCCs**, the global capability centres of banks, retailers and product firms (JPMorgan, Goldman Sachs, Walmart Global Tech, Target, Lowe's, Wells Fargo, and many more). Their loops differ from big tech: they go deep on **the tools on your resume** and on **project experience**.

---

## 1. Services and consulting firms
```
Online assessment → Technical 1 → Technical 2 / client round → Managerial → HR
```
| Round | Typical content | Prepare with |
|---|---|---|
| Online assessment | Aptitude (freshers), SQL, Python, MCQs on Spark/cloud | Ch 1 lessons 04–11, Ch 2 |
| Technical 1 | SQL queries on paper or shared screen; PySpark transformations; "explain your project" | Ch 1, Ch 9, Ch 24 lesson 10 |
| Technical 2 / client | Every tool on your resume: ADF, Databricks, Snowflake, Airflow, AWS Glue. Scenario questions: "the job failed at 3 AM, what do you do?" | Ch 6, 16–18, 23 |
| Managerial | Delivery under pressure, client communication, estimates, team conflicts | Ch 24 lesson 09, Ch 28 lesson 08 |
| HR | Notice period, location, compensation, joining date | Lesson 14 |

**What wins here:** depth on your *own* project (architecture, volumes, your exact part), confident scenario answers, and knowing your tools' settings: cluster config, ADF triggers, Snowflake warehouse sizes, Airflow retries.

**Lateral hires:** expect "rate yourself out of 10 in PySpark", then questions set at that level. Rate honestly: claiming 9 and then missing basics hurts more than saying 7.

## 2. GCCs (banks, retail, product captives)
```
HackerRank test → Technical 1 (SQL + Python) → Technical 2 (Spark, cloud, design) → Hiring manager → HR
```
| Trait | What it means for you |
|---|---|
| Closer to product companies | DSA-lite coding, real SQL depth, some system design for senior roles |
| Regulated domains (banking, insurance, health) | Expect data security, PII, audit and lineage questions (Ch 20, Ch 26 lessons 08–10) |
| Global teams | Communication and stakeholder questions matter: you'll work with US/UK time zones |
| Stack | Often Spark/Databricks + Snowflake + Airflow + AWS or Azure; Kafka in payments and retail |

## 3. The project deep-dive (asked everywhere, decisive here)
Have answers ready for each of these, with numbers:

| Question | Your answer should contain |
|---|---|
| Walk me through the architecture | Sources → ingestion → storage layers → transforms → serving → orchestration → monitoring |
| What volume? | Rows/day, GB/day, number of tables, SLA |
| What exactly did you build? | Your components, not the team's |
| Hardest problem? | Symptom → root cause → fix → result in numbers |
| How do you handle failures / reruns? | Idempotent writes, retries, alerts, backfill process |
| How did you optimise? | Before/after runtime or cost, and what changed (partitioning, broadcast, file sizes) |
| How is it deployed? | Git, CI/CD, environments, approvals |

## 4. Scenario questions you will get
"Job is running 3× slower since yesterday." · "Duplicates appeared in the target." · "Source added a column." · "Data arrived late." · "Client says the dashboard is wrong." · "Reduce our cloud bill by 30%." All of these are worked through in Ch 23, with labs that break and fix each one.

## 5. Switching from services to a product company or GCC
- Close the **DSA and SQL depth** gap: Ch 24 + lesson 05 here.
- Turn delivery stories into **ownership** stories with numbers.
- Add **one project you built end to end yourself** (the capstone, when added) so you can go deeper than "the client's architecture".
- Expect a level conversation (lesson 02): a "Senior Associate" title might map to DE II.

## Check yourself
1. What decides most services-firm technical rounds?
2. Why do GCC interviews ask about PII and audit?
3. List the seven project deep-dive questions and the numbers you'd quote.

---

**Next:** [05: Product-Analytics SQL (DAU, Retention, Funnels, Cohorts, A/B)](05-product-analytics-sql.md)

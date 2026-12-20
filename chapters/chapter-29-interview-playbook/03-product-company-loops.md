# 03: Product and Big-Tech Company Loops

> Product companies (big tech, consumer apps, SaaS) test fundamentals deeply and care about how you think about the *product*: metrics, users, experiments. Below are the patterns candidates commonly report. Loops change every year, so **always ask your recruiter for the exact rounds**. Recruiters will tell you, and many send a prep guide.

---

## 1. The common shape
```
Recruiter → OA or phone screen (SQL + Python) → loop of 4–6:
  SQL deep-dive · coding · data modeling · system design · product sense / metrics · behavioral
```
| Round | Typical content | Prepare with |
|---|---|---|
| SQL | 2–4 problems rising in difficulty; windows, self-joins, cohorts, funnels | Ch 1, lesson 05 (21 problems) |
| Coding | Python data processing (dedupe, sessionize, parse logs); easy–medium DSA | Ch 24 lessons 02–06, lesson 07 here |
| Modeling | "Model FoodRun orders, refunds, deliveries"; grain, SCD, facts vs dims | Ch 4 lessons 04–08, 15–16 |
| Design | Batch/stream pipeline at scale with numbers | Ch 22, Ch 26 |
| Product sense | Define metrics, diagnose a drop, read an A/B test | Lessons 05–06 here |
| Behavioral | Ownership, conflict, failure, impact | Ch 24 lessons 08–10 |

## 2. Company patterns (commonly reported; confirm with your recruiter)
| Company type | What stands out | How to prepare |
|---|---|---|
| **Amazon** | Every round also tests **Leadership Principles** (Ownership, Dive Deep, Bias for Action, Customer Obsession…). One interviewer is a **Bar Raiser** from another team who can veto. DE loops lean on SQL, modeling, ETL design and behavioral | Two STAR stories per principle, with numbers. Practise "dive deep" follow-ups: "what exactly did *you* do?" |
| **Google** | Structured coding and SQL; general cognitive ability; "Googleyness"; a **hiring committee** decides from written feedback, not the interviewers | Think out loud in a structured way; write clean, tested code; your notes become the interviewer's evidence |
| **Meta** | DE loops are known for **SQL + Python + product sense + data modeling** together, often on one product scenario. Speed matters | Lesson 05–06 drills; practise 4 SQL questions in 30 minutes |
| **Microsoft** | Several technical rounds plus a final round with a senior leader; Azure, Fabric and Databricks show up for data roles | Ch 18 Azure lessons, Ch 34 (Fabric) when you add it, Ch 6 |
| **Uber, Swiggy, Zomato, Flipkart-style consumer apps** | Real-time and geo data, high scale, metric diagnosis | Ch 13–14 streaming, Ch 22 designs, lesson 06 |
| **SaaS (Atlassian, Salesforce-style)** | Multi-tenant data, values interview, take-homes are common | Lesson 08 take-home; multi-tenant design (Ch 22 additions) |
| **Netflix/Airbnb-style** | Experimentation platforms, data quality, very senior bar | A/B testing (lesson 05 P17), Ch 20 |

## 3. Product sense in one page
**Define a metric:** goal → user action → metric → guardrail.
- Goal: more people get food fast. Action: place an order. North-star: weekly ordering users. Guardrails: delivery time p90, cancellation rate, support tickets.

**A good metric** is tied to value, moves when the product changes, is hard to game, and is cheap to compute daily.

**Read an A/B test:** check the sample ratio first (50/50 split really 50/50?), then the primary metric with a confidence interval, then the guardrails, then novelty effects. Never peek and stop early. `two_proportion_z` in [project/analytics/problems.py](project/analytics/problems.py) does the maths.

## 4. Common traps
- Jumping into SQL without asking about duplicates or time zones.
- Answering product questions with tools ("I'd use Kafka") instead of metrics.
- Behavioral stories with no measurable result.
- Ignoring the hints: an interviewer's question is usually a hint.

## 5. One-week sprint before a product-company loop
| Day | Do |
|---|---|
| 1 | 6 SQL problems from lesson 05, timed at 10 min each |
| 2 | 4 PySpark prompts from lesson 07 + 4 Python ones from Ch 24 lesson 06 |
| 3 | Model 2 schemas out loud (Ch 4 lesson 16) |
| 4 | 1 full design with numbers (Ch 22) |
| 5 | 3 metric-diagnosis drills (lesson 06) |
| 6 | Behavioral: 8 stories, timed at 2 minutes each |
| 7 | Full mock: `python project/mock/mock_loop.py --track product --level <yours>` |

## Check yourself
1. What is a Bar Raiser and why does it change how you answer?
2. Define a north-star metric and two guardrails for FoodRun.
3. What do you check first when reading an A/B test result?

---

**Next:** [04: IT Services, Consulting and GCC Loops](04-services-and-gcc-loops.md)

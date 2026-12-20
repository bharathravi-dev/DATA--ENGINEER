# 06: Metric Diagnosis ("Orders Dropped 12%: Why?")

> After the SQL, product companies often ask an open question: a metric moved, find out why. They're testing structured thinking, not a magic answer. The same skill is used every week on the job, when a dashboard looks wrong.

---

## 1. The framework: check data, slice, explain, act
| Step | Ask | Example for "orders −12% WoW in Pune" |
|---|---|---|
| 1. **Is it real?** | Is the data complete and correct? | Pipeline late? Partition missing? Timezone change? Definition changed? Bot filter? |
| 2. **How big and since when?** | Sudden or gradual? One day or a trend? | Dropped on Tuesday, stayed down = step change |
| 3. **Is it seasonal or external?** | Same week last year, holidays, weather, competitor, outage | Diwali week last year also dipped? IPL final? Rain? |
| 4. **Slice it** | Platform, app version, city zone, new vs returning, channel, restaurant, payment method | Android only, app version 8.2 only |
| 5. **Decompose the metric** | orders = active users × sessions per user × conversion | Users flat, sessions flat, conversion down at checkout |
| 6. **Find the cause** | Release, experiment, price change, supply issue, marketing stopped | 8.2 release broke UPI checkout |
| 7. **Act and prevent** | Fix, roll back, alert, add a test | Roll back, add a checkout-success alert per version |

**Say step 1 first, every time.** Interviewers love a candidate who checks the pipeline before the product: "Before I blame the product, I'd check that yesterday's partition loaded fully and nothing changed in the metric definition."

## 2. Decomposition trees
```
Revenue = Orders × AOV
Orders  = Active users × Sessions/user × Session→order conversion
Conversion = Π (step conversion along the funnel)            ← lesson 05 P07
Active users = New + Retained + Resurrected                  ← lesson 05 P15
```
Compute each factor for the two periods. The factor that changed the most is where to dig.

## 3. Mix shift (Simpson's paradox)
Overall conversion can fall while **every** platform's conversion rises, if traffic moves toward the lower-converting platform. With FoodRun numbers: web converts 7.85%, iOS 23.89% (lesson 05 P08). A marketing push that brings many web users lowers the average without anything breaking.

**Check:** compare *within-segment* rates and the *segment mix* separately before concluding.

## 4. Four drills
Try each out loud in 5 minutes, then read the model answer in [17-solutions.md](17-solutions.md).
1. Orders dropped 12% week over week in Pune.
2. DAU is up 8% but revenue is flat.
3. Android checkout conversion fell after a release.
4. The CEO's dashboard and Finance's report disagree on revenue by 3%.

## 5. The data engineer's checklist for "the number looks wrong"
| Check | Query or tool |
|---|---|
| Row counts per partition vs last 7 days | `SELECT dt, COUNT(*) … GROUP BY dt` (Ch 20 lesson 10) |
| Freshness: max event time per source | Freshness checks (Ch 20) |
| Duplicates on the business key | `GROUP BY key HAVING COUNT(*) > 1` (Ch 23 lesson 08) |
| Late data still arriving | Compare counts at T+1 and T+3 (Ch 23 lesson 04) |
| Definition drift | Compare today's SQL with the semantic layer or metric definition (Ch 25 lesson 09) |
| Timezone | UTC vs local day boundaries (the take-home in lesson 08 has this trap) |
| Filters | Test users, cancelled orders, refunds included or not? |

Most "wrong dashboard" incidents are one of these seven. Ch 23's mini project breaks a dashboard on purpose; the BI chapter (Ch 30) adds tests that catch these before users do.

## Check yourself
1. What is always step 1, and why?
2. Decompose orders into three factors.
3. Explain mix shift with a two-segment example.

---

**Next:** [07: PySpark Live Coding](07-pyspark-live-coding.md)

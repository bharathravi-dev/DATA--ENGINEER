# 18: Interview Questions

> Questions about product analytics, metrics, experiments and the interview process itself. 🟢 basic · 🟡 intermediate · 🔴 advanced. The lesson number is in brackets.

## A. Product-analytics SQL (Q1–Q12)

**Q1 🟢 How do you compute DAU, and why start from distinct (user, day)?** *(05)*
`COUNT(DISTINCT user_id)` per day. Reducing to distinct (user, day) first makes every later metric (MAU, retention, streaks) simpler and avoids counting one user's many events.

**Q2 🟡 Why can't MAU be computed by summing DAU?** *(05)*
Distinct counts aren't additive: a user active on 10 days would be counted 10 times. Join each day to the activity in its 30-day window, or merge per-day HyperLogLog sketches at scale.

**Q3 🟡 What is DAU/MAU and what does it tell you?** *(05)*
Stickiness: the share of monthly users who show up on a given day. Higher means habitual use. Food delivery is naturally lower than messaging apps, so compare it with your own history, not across categories.

**Q4 🟡 Write the join for day-7 retention. What are the traps?** *(05)*
`LEFT JOIN act ON act.user_id = u.user_id AND act.d = u.signup_date + 7`, denominator = cohort size. Traps: `INNER JOIN` (inflates retention), including cohorts younger than 7 days, and unclear time zones on the day boundary.

**Q5 🟡 Classic vs rolling (unbounded) retention?** *(05)*
Classic: active *on* day N. Rolling: active on day N *or later*. Rolling is always higher, so state which one you're computing.

**Q6 🟡 Strict vs loose funnel?** *(05)*
Loose counts sessions with each event at all. Strict counts a step only if all earlier steps happened before it. Ask which the business wants. Strict is usually right for UX analysis.

**Q7 🟡 How do you find users active N days in a row?** *(05)*
Gaps and islands: distinct (user, day), then `day - ROW_NUMBER() OVER (PARTITION BY user ORDER BY day)` is constant within a streak. Group by it and keep groups with `COUNT(*) >= N`.

**Q8 🟡 Rolling 7-day sum when some days have no data?** *(05)*
Build a calendar spine (`generate_series`/`range`) and left join it, then use a rows frame. Or use a `RANGE` frame on a date or day number. A rows frame on sparse data silently covers more than 7 days.

**Q9 🔴 What is an ASOF join and when do you need it?** *(05)*
It joins each row to the latest matching row at or before its time: last-touch attribution, the price in effect at order time, the exchange rate. Supported in DuckDB, Snowflake (`MATCH_CONDITION`), kdb and pandas `merge_asof`. Without it: a range join plus `ROW_NUMBER() … ORDER BY t DESC = 1`. Watch for ties.

**Q10 🟡 Median vs mean for time-to-first-order?** *(05)*
The median: time distributions are skewed by a few users who order months later, which drags the mean up. Report p50 and p90.

**Q11 🔴 How would you compute retention for 500M users a day?** *(05)*
Precompute a daily `user_activity(user_id, day)` table, partitioned by day. Build cohort tables incrementally (append today's activity to existing cohorts). Use approximate distinct counts (HLL) for dashboards and exact counts for finance. Never rescan raw events.

**Q12 🟡 Define resurrected vs retained vs new users.** *(05)*
New: first active this period. Retained: active this period and the previous one. Resurrected: active this period, not the previous one, but active at some earlier time. Churned: active in the previous period, not this one.

## B. Metrics and experiments (Q13–Q22)

**Q13 🟢 What makes a good metric?** *(03)*
Tied to user or business value, sensitive to product changes, hard to game, cheap and reliable to compute, with a clear definition.

**Q14 🟡 What is a guardrail metric?** *(03)*
A metric that must not get worse while you optimise the primary one: delivery time, cancellations, complaints, latency.

**Q15 🟡 A metric dropped. What's your first step?** *(06)*
Check that it's real: data completeness, pipeline delays, definition changes, filters, time zone. Then the shape over time, seasonality, slices, decomposition, root cause, action.

**Q16 🟡 Decompose revenue.** *(06)*
Revenue = orders × AOV; orders = active users × sessions per user × conversion; conversion = the product of the funnel steps.

**Q17 🔴 Explain Simpson's paradox with a real example.** *(06)*
Overall conversion falls while every platform's conversion rises, because the traffic mix moved toward a low-converting platform. Always check segment rates and segment mix separately.

**Q18 🟡 How do you read an A/B test result?** *(03, 05)*
Check the sample ratio first, then the pre-registered primary metric with its confidence interval and p-value, then guardrails, then novelty and segment effects. Don't stop early because the p-value dipped below 0.05.

**Q19 🔴 What is a sample ratio mismatch and why does it matter?** *(17)*
The observed split differs from the planned one (54/46 instead of 50/50) beyond chance. It means assignment or logging is broken, so the result is biased and can't be trusted.

**Q20 🔴 How does a data engineer support experimentation?** *(03)*
Reliable assignment logging, exposure events, a metrics layer with consistent definitions, daily experiment tables per user, SRM checks and guardrail alerts, and backfills when a metric definition changes.

**Q21 🟡 Two-proportion z-test: what goes into it?** *(05)*
Successes and trials per variant. The pooled proportion gives the standard error; z = difference / SE; the p-value comes from the normal distribution. For FoodRun's test: z ≈ 5.86.

**Q22 🟡 The CEO's dashboard and Finance disagree. What do you do?** *(06)*
Find the definition difference (filters, refunds, taxes, time zone, freshness), agree on one definition in a semantic layer, reconcile both to it, and add a test that compares them every day.

## C. The interview process (Q23–Q35)

**Q23 🟢 What signals does a technical round score?** *(01)*
Problem solving, correctness, communication, trade-offs, edge cases and testing.

**Q24 🟢 What do you do in the first 3 minutes of a SQL round?** *(01)*
Clarify grain, volume, duplicates, nulls, time zone and expected output; sketch a small example.

**Q25 🟡 What separates a senior answer from a mid-level one?** *(02)*
Numbers, failure modes raised without prompting (late data, reruns, schema drift), explicit trade-offs, and talking about consumers and operations.

**Q26 🟡 What is a Bar Raiser?** *(03)*
An interviewer from outside the hiring team at Amazon who protects the hiring bar and can veto. Every answer also gets read against the Leadership Principles.

**Q27 🟡 How are services-firm interviews different from product companies?** *(04)*
More depth on resume tools and your project, scenario questions, client communication; less DSA and product sense.

**Q28 🟡 Walk me through your project. What must your answer include?** *(04)*
Architecture end to end, volumes and SLA, your exact part, the hardest problem with numbers, failure handling, optimisation results, deployment.

**Q29 🟡 What do reviewers look for first in a take-home?** *(08)*
A README with assumptions and run instructions, then that it runs, then tests on the tricky cases.

**Q30 🟡 Name traps commonly planted in take-home data.** *(08)*
Duplicates across files, updates to the same key, nulls and negative values, bad timestamps, timezone day boundaries, unknown dimension keys, reruns.

**Q31 🔴 How do you use an AI assistant well in an AI-allowed round?** *(09)*
Frame first, generate in small steps, read every join, window and denominator, test on edge cases, explain the result in your own words.

**Q32 🔴 Give three bugs AI assistants often write in SQL.** *(09)*
Summing distinct counts, an INNER JOIN that changes the denominator, a window missing `PARTITION BY`, a rows frame over sparse days, missing tie-breaks.

**Q33 🟢 What's the resume bullet formula?** *(10)*
Verb + what you built + tool + measurable result.

**Q34 🟡 How do you answer "What's your expected CTC?"** *(14)*
Ask for the band first when you can; otherwise give a researched range whose bottom is your target, anchored on the role, not only a percentage hike.

**Q35 🟡 How do you compare two offers?** *(14)*
Fixed pay first, then realistic variable, conservative equity, level, scope and learning, team, stack, on-call and stability.

---

**Next:** [19: Practice Plan and Checklist](19-practice-plan-and-checklist.md)

# 06 · Reviewing Other Engineers' Designs and Code ⭐⭐

> Lab: [lab_06_reviews_mentoring.py](project/labs/lab_06_reviews_mentoring.py) sections 1–2 · output: [results](project/results/labs/lab_06_reviews_mentoring.txt) · tool: [review.py](project/tools/review.py)

At senior level you review far more than you write. A good review protects production, and it also teaches. A bad review is a list of 30 opinions that the author either ignores or resents.

## 1. Code review: severity first

The lab reviews a junior's pull request ([pr_daily_revenue.py](project/docs/pr_daily_revenue.py)):

```
issue (blocking) pr_daily_revenue.py:5: a credential is in the code. Read it from the secret store; rotate it if this was ever pushed.
issue (blocking) pr_daily_revenue.py:13: appending makes re-runs double the day's revenue. How would you make this safe to re-run?
suggestion (major) pr_daily_revenue.py:9: SELECT * reads every column and every day, then filters in pandas.
question (major) pr_daily_revenue.py:11: refunds count as 0 here. Finance's rule subtracts refunds. Which is intended?
suggestion (major): no tests. One unit test for the net-amount rule and one for a re-run would catch both issues above.
+ 2 smaller points, in one comment
```

| Severity | Meaning | Examples |
|---|---|---|
| **Blocking** | Must change before merge | Secrets, data loss, double counting, security holes, broken contracts |
| **Major** | Should change, or explain why not | Wrong business rule, missing tests, big performance problem |
| **Minor** | Worth doing | Clarity, small performance wins |
| **Nit** | Taste | Naming, unused imports. Group them, or leave them to the linter |

The labels follow the *Conventional Comments* style (issue, suggestion, question, nitpick), which makes the intent of each comment clear.

## 2. Comments that teach
- **Ask when the author can find the answer:** "How would you make this safe to re-run?" teaches more than "use MERGE".
- **Give the reason**, and link the standard (a lesson, an ADR, the style guide).
- **Separate the person from the code:** "this line appends", not "you forgot".
- **Say what's good**, specifically. It tells the author what to keep doing.
- **Automate the nits.** Formatters, linters and secret scanners in CI (Ch 19) so humans review logic.

## 3. Design review: lead with what changes the design

The weak design doc from lesson 03 has 20 lint problems, and its diagram has 8 more. Sending 28 comments buries the important ones. The lab sends three:

1. What problem, for whom? Start from Finance's close, with numbers.
2. Compare at least two options, including the simplest. Why streaming if Finance needs 07:00?
3. What will this not do? The scope is three projects.

Then it attaches the full lint output for the author to work through.

**A design review checklist**, in the order to ask:
1. Is this the right problem? (requirements, users, numbers)
2. Were real alternatives considered?
3. Does it meet the NFRs (scale, freshness, reliability, security, cost)? (Ch 26)
4. What happens when each part fails?
5. Who runs it? Is it on the golden path (Ch 27)?
6. Can it be delivered in phases, and can it be rolled back?

## 4. Being reviewed
Ask for the review you want ("I need a check on the cost model, not the naming"). Thank people, answer every comment, and don't defend a point you can't support with a requirement or a number.

## Interview angle
"How do you review a design?" Requirements first, then alternatives, NFRs, failure modes, operations, rollout. Lead with the few issues that change the design, label severity, phrase comments to teach, and automate the rest.

---

**Next:** [07 · Mentoring Juniors](07-mentoring-juniors.md)

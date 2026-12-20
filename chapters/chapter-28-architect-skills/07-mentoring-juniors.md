# 07 · Mentoring Juniors ⭐

> Lab: [lab_06_reviews_mentoring.py](project/labs/lab_06_reviews_mentoring.py) section 3 · output: [results](project/results/labs/lab_06_reviews_mentoring.txt)

An architect's reach is limited by how many people can make good decisions without them. Mentoring is how that number grows.

## 1. A growth plan from a skills matrix

```
skill                        now  target
testing                        1       3   <- focus
idempotency/reliability        1       3   <- focus
security                       2       3
...
Next 6 weeks (two gaps at a time, both tied to real work):
  - testing: add unit + re-run tests to this PR, then to one more pipeline
  - idempotency/reliability: fix the append, then own one backfill end to end with a runbook
```

The rules behind it:
- **Two gaps at a time.** More and nothing improves.
- **Tie each gap to real work** the person is already doing. Courses come second.
- **Make the target observable:** "owns a backfill end to end with a runbook", not "understands reliability".
- **Review every two weeks**, with the person writing the update.

## 2. Ways to mentor
| Method | When |
|---|---|
| **Pairing** | New areas; let them drive, you navigate |
| **Code and design reviews** | Every week; the comments from lesson 06 are the lessons |
| **Stretch tasks with a safety net** | Own a small design doc, with your review before it goes wider |
| **"What would you do?"** | Before giving an answer, ask for theirs |
| **Sharing context** | Bring them to the meeting where the trade-off was decided |
| **Sponsorship** | Put their name on the work, and recommend them for the next step |

## 3. Things that don't work
- Taking the keyboard to "just fix it".
- Feedback only at review time, months later.
- Mentoring by lecture: no practice, no change.
- Treating every junior the same. Ask what they want to grow into.

## 4. Scaling mentoring
- Write things down: ADRs, design docs, runbooks and this course's style of lessons are mentoring that works while you sleep.
- Run a design review club: one doc a week, everyone reviews, and juniors present.
- Golden paths (Ch 27) encode good practice, so juniors start from the right default.

## Interview angle
"How do you develop junior engineers?" A skills matrix agreed with them, two focus areas at a time tied to real work, reviews written to teach, stretch tasks with a safety net, and regular check-ins. Show one example of someone you helped grow.

---

**Next:** [08 · Working with Stakeholders, Including Saying "No" with Reasons](08-stakeholders-and-saying-no.md)

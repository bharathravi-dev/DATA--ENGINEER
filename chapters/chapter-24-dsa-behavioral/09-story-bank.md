# 09: Your Story Bank: Challenge, Failure, Conflict, Ownership, Tight Deadline

> Prepare 6–8 stories that can each answer several questions. Then any behavioral question becomes "which of my stories fits?" instead of improvising under pressure.

---

## 1. The questions behind each theme
| Theme | Typical questions |
|---|---|
| **Challenge** | Hardest technical problem you solved? A bug that took days? |
| **Failure** | A time you failed / made a mistake / broke production? |
| **Conflict** | Disagreed with a teammate or manager? Pushed back on a requirement? |
| **Ownership** | Went beyond your role? Took responsibility for something nobody owned? |
| **Tight deadline** | Delivered under time pressure? Had to cut scope? |
| Plus | Learned something fast; influenced without authority; helped a teammate; handled ambiguity; got critical feedback |

## 2. Build the bank
Fill a table like this (keep it in your notes, not in a public repo if it names real people):
| # | Story (one line) | Themes it covers | Number in the result |
|---|---|---|---|
| 1 | Restated a week of revenue after a time-zone bug | ownership, challenge, failure (my refactor) | 3 days fixed in 2 h; 0 differences since |
| 2 | Cut a skewed Spark job from 2 h to 20 min | challenge, performance | 6× faster |
| 3 | Disagreed about streaming vs batch for a dashboard | conflict, influence | saved ~$X/month, met the 5-min SLA |
| 4 | Backfilled a year under a deadline, resumable | tight deadline, planning | 12 months verified, no daily SLA missed |
| 5 | Introduced data tests after a duplicate incident | ownership, learning | incidents per month 3 → 0 |
| 6 | Learned Kafka in a week for a project | learning fast | |
Chapters 22–23 give you concrete technical material; your job or projects give the people and stakes.

## 3. Shaping each theme
- **Challenge:** show your debugging method (Ch 23 lesson 01) and one clever decision.
- **Failure:** own it in the first sentence, show the fix, then the systemic prevention (tests, alerts, process). End on what you do differently now.
- **Conflict:** disagree about the *work*, not the person; show you listened, used data, found a compromise or committed once decided ("disagree and commit").
- **Ownership:** something was falling through the cracks; you noticed, acted, and kept others informed.
- **Tight deadline:** prioritised ruthlessly, cut scope with the stakeholder's agreement, communicated risk early, delivered the important part.

## 4. Practise
1. Write each story with [star_template.md](project/behavioral/star_template.md) and run `star_check.py` on it.
2. Say it out loud with a timer; record and listen once.
3. Prepare follow-ups: "What would you do differently?", "What did your manager say?", "What was the hardest part?", "How did you measure it?"
4. Map each likely question at your target company to a story.

---

**Next:** [10: "Explain Your Project End to End" (2-Minute and 10-Minute Versions)](10-explain-your-project.md)

# 15: Mini Project: A Full Mock Loop

> Run a complete, timed interview loop on yourself (or with a friend as interviewer), score it with the same rubric companies use, and fix the weakest round before the real one. Do this twice: once 2 weeks before your interviews, once 3 days before.

**Code:** [project/mock/mock_loop.py](project/mock/mock_loop.py) generates a loop for a track (product, gcc, service) and level (junior, mid, senior, staff). It draws questions from all **1,000+ interview questions** in the course, the 21 SQL problems, the PySpark prompts, the system design prompts and the metric drills.

---

## 1. Generate your loop
```bash
cd project && source .venv/bin/activate
python mock/mock_loop.py --track product --level senior --seed 7 --out results/my_loop.md
```
A real example is in [project/results/mock_loop_product_senior.md](project/results/mock_loop_product_senior.md): 7 rounds, 320 minutes. For a service-firm loop:
```bash
python mock/mock_loop.py --track service --level mid --out results/my_service_loop.md
```

## 2. Run it
| Round | How to run it alone | With a friend |
|---|---|---|
| Recruiter screen | Record your 90-second pitch on your phone and play it back | They ask; you answer |
| SQL | `python analytics/practice.py prompt <ID>`, 10 min per problem, then `check` | They watch you share your screen and ask follow-ups |
| Coding | Delete a function body in `pyspark_live/live_coding.py`, rewrite it, run its test | Same, and they ask "what if it's 1 TB?" |
| Modeling / design | Whiteboard or paper; talk out loud; record it | They play the interviewer from Ch 22 lesson 01 |
| Product sense | One drill from lesson 06, 5 min to structure, 10 min to talk | They push back on your first hypothesis |
| Behavioral | Two stories, 2 minutes each, from your Ch 24 story bank | They ask "what did *you* do?" twice |

Keep to the minutes in the file. Running out of time is part of the signal.

## 3. Score it
Each round's table has five signals scored /4: **problem solving, correctness, communication, trade-offs, edge cases/testing** (lesson 01). Then a verdict per round.

| Overall | Rule of thumb |
|---|---|
| Ready | No round below 2, at least half the rounds at 3+ |
| Close | One round at 2, others 3+: fix that one area |
| Not yet | Two or more rounds at 2 or below: do the 14-day plan (lesson 13) first |

## 4. Debrief (the useful part)
Fill the "Debrief" section at the end of the file:
1. Weakest round and why.
2. The one thing to fix before the next mock.
3. Every question you couldn't answer goes into `missed.md` (lesson 13 spaced repetition).

## 5. Deliverables
- [ ] `results/my_loop.md` with scores filled in for every round
- [ ] Your SQL files for the SQL round, all passing `practice.py check`
- [ ] A recording (or notes) of the design and behavioral rounds
- [ ] `missed.md` with at least the questions you missed
- [ ] A second mock loop a week later, with a higher score in the weakest round

## 6. Extension
- Run the gcc and service tracks too. If you're applying to all three kinds of company, the mix of rounds is different.
- Swap roles: interview a friend with a generated loop. Scoring someone else teaches you what a good answer sounds like.

---

**Next:** [16: Exercises](16-exercises.md)

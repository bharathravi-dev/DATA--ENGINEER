# 11: Mini Project: A Mock Interview Loop

> Rehearse the real thing: one 45-minute coding round and one 30-minute behavioral round, timed, with a scoring rubric. Do it alone first, then with a friend acting as the interviewer.

---

## 1. Round A: coding (45 minutes)
Pick two problems you have **not** solved before: one easy (15 min) and one medium (30 min) from lesson 07's list, or one DE-style prompt from lesson 06.
- Follow the six-step routine from lesson 01 out loud (record audio).
- Write tests in the style of [tests/test_dsa.py](project/tests/test_dsa.py): a brute-force version and random inputs.
- Afterwards, add your solution to `project/dsa/` and its test, and run `pytest -q tests`.

**Rubric**
| Area | 1 (weak) | 3 | 5 (strong) |
|---|---|---|---|
| Understanding | starts coding immediately | asks some questions | restates, edge cases, example |
| Approach | jumps to code | brute force then fix | brute force, insight, complexity before coding |
| Code | buggy, unclear | works, messy | clean, well named, idiomatic |
| Testing | none | runs the example | traces example + edge cases, fixes bugs calmly |
| Communication | silent | explains when asked | thinks aloud throughout |

## 2. Round B: behavioral (30 minutes)
Your friend asks four questions from lesson 14, plus "explain your project" (2-minute version) and one follow-up per answer.
- Use stories from your bank (lesson 09). Check each written story with `star_check.py` beforehand.

**Rubric**
| Area | 1 | 3 | 5 |
|---|---|---|---|
| Structure | rambling | mostly STAR | clear STAR, 2 minutes |
| Ownership | "we" only | some "I" | clear personal actions and decisions |
| Evidence | vague | some specifics | numbers, names of tools, outcomes |
| Reflection | none | generic | specific lesson, changed behaviour |
| Fit | off-topic | answers the question | answers it and shows the trait asked about |

## 3. After the loop
- Score yourself honestly; pick the two lowest areas and practise only those for a week.
- Redo the loop every two weeks with new problems and different questions.
- Keep the recordings; listening to your first and fifth attempt is motivating.

---

**Next:** [12: Exercises](12-exercises.md)

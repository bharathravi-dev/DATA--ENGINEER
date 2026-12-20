# Chapter 24: DSA Basics & Behavioral Rounds

> Part of the [Data Engineering Roadmap](../../DATA_ENGINEERING_ROADMAP.md#chapter-24-dsa-basics--behavioral-rounds) (Part F: Interview Preparation).
> Previous: [Chapter 23: Production Scenario Questions](../chapter-23-production-scenarios/README.md) · Next: [Chapter 25: Architecture Patterns & Trade-offs](../chapter-25-architecture-patterns/README.md)
>
> **Before you start:** Finish Ch 23 (and Ch 1 for the SQL problems). Needs Python only.

## Why this chapter matters
- **Product companies run a coding round** even for data engineers. It's easy-to-medium, pattern-based, and very learnable.
- **Behavioral rounds decide offers.** Good engineers lose offers by rambling, saying "we", or having no numbers. STAR and a prepared story bank fix that.
- **"Explain your project"** opens most interviews. A sharp 2-minute version sets the tone for everything after.

## How this chapter is organised
DSA lessons by pattern, each backed by working Python in [project/dsa/](project/dsa/): 43 problems, every one tested against a brute-force version on random inputs, plus a timing lab that shows Big-O on real numbers and a lesson of data-engineering-style coding problems (dedup, sessionize, top-N, hash join, log parsing, SCD2). Then behavioral lessons with a STAR template, an example story, a project-pitch template and a script that checks your stories. The mini project is a timed mock interview loop. Outputs from 2026-12-15 in [project/results/](project/results/).

| File | What you'll learn | Time |
|---|---|---|
| [01-dsa-rounds-for-data-engineers.md](01-dsa-rounds-for-data-engineers.md) ⭐⭐ | The round, Big-O with timings, the Python toolkit, a routine for any problem | 45 min |
| [02-arrays-strings-hashmaps.md](02-arrays-strings-hashmaps.md) ⭐⭐ | One pass with a hashmap; prefix sums; 10 problems | 1.5 hrs |
| [03-two-pointers-sliding-window.md](03-two-pointers-sliding-window.md) ⭐⭐ | Sorted pointers, fixed/variable windows, monotonic deque; 10 problems | 1.5 hrs |
| [04-sorting-binary-search.md](04-sorting-binary-search.md) ⭐ | Merge sort, lower bound, rotated arrays, binary search on the answer; 8 problems | 1 hr |
| [05-stacks-queues-heaps.md](05-stacks-queues-heaps.md) ⭐ | Monotonic stacks, queues, heaps, topological sort; 8 problems | 1 hr |
| [06-data-engineering-coding-problems.md](06-data-engineering-coding-problems.md) ⭐⭐ | SQL patterns in Python: dedup, sessionize, top-N, joins, parsing, SCD2 | 1 hr |
| [07-practice-plan-100-problems.md](07-practice-plan-100-problems.md) ⭐⭐ | 102 problems by pattern, routine, spaced repetition | 20 min |
| [08-behavioral-star.md](08-behavioral-star.md) ⭐⭐ | What's assessed, STAR, common mistakes, `star_check.py` | 45 min |
| [09-story-bank.md](09-story-bank.md) ⭐⭐ | Challenge, failure, conflict, ownership, tight deadline | 1 hr + writing |
| [10-explain-your-project.md](10-explain-your-project.md) ⭐⭐ | 2-minute and 10-minute versions | 45 min + practice |
| [11-mini-project-mock-interview-loop.md](11-mini-project-mock-interview-loop.md) ⭐⭐ | **Mini project:** timed coding + behavioral rounds with rubrics | 1.5 hrs |
| [12-exercises.md](12-exercises.md) | 20 exercises | |
| [13-solutions.md](13-solutions.md) | Solutions (6 checked against brute force) | |
| [14-interview-questions.md](14-interview-questions.md) | Coding follow-ups, 14 behavioral questions, questions to ask | |
| [15-practice-plan-and-checklist.md](15-practice-plan-and-checklist.md) | 8-week plan and roadmap checklist | |

## How to use this chapter
1. `cd project && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` (only pytest; everything else is the standard library).
2. `./run_local.sh` runs the DSA tests, the timing lab, the solutions and the STAR check on the example story (seconds).
3. Write your stories in `project/behavioral/` and check them: `python star_check.py behavioral/my_story.md`.

## Where this connects
| Earlier | Later |
|---|---|
| Ch 1: SQL window functions (the twins of lesson 06's problems) | Ch 25–28: architect skills include explaining trade-offs, the same muscle as behavioral answers |
| Ch 2: Python | Ch 28: stakeholder communication and saying no |
| Ch 22–23: designs and incidents become your stories | |

## Key references
| Resource | Why |
|---|---|
| [NeetCode roadmap](https://neetcode.io/roadmap) | Pattern-ordered problem list with videos |
| [LeetCode](https://leetcode.com/problemset/) | Practice problems |
| [Python `collections`](https://docs.python.org/3/library/collections.html), [`heapq`](https://docs.python.org/3/library/heapq.html), [`bisect`](https://docs.python.org/3/library/bisect.html) | The toolkit |
| *Cracking the Coding Interview*, Gayle Laakmann McDowell | Classic problems and the behavioral chapter |
| [Amazon Leadership Principles](https://www.amazon.jobs/content/en/our-workplace/leadership-principles) | A good map of what behavioral questions probe, even outside Amazon |

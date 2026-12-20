# 14: Interview Questions

## Coding round: what you'll be asked around the code
1. What's the time and space complexity? Can you do better?
2. What if the input doesn't fit in memory? (stream, external sort, hash-partition into files, or Spark)
3. What edge cases did you consider? (empty, one element, duplicates, negatives, ties, unicode)
4. How would you test this? (examples, edge cases, brute-force comparison on random inputs)
5. Why a dict here and not a list? Why a heap and not sorting everything?
6. How would this run in SQL / Spark? (dedup → ROW_NUMBER, top-k → window, join → hash join)

## Behavioral questions (map each to a story)
7. Tell me about yourself. (90 seconds: present role/learning, past, why this role)
8. Explain your project end to end. (2 minutes, then deeper)
9. The hardest technical problem you've solved.
10. A time you failed or made a mistake.
11. A time you disagreed with a teammate or manager.
12. A time you took ownership of something outside your role.
13. A time you delivered under a tight deadline.
14. A time you had to learn something new quickly.
15. A time you received critical feedback.
16. A time you improved a process.
17. A time you dealt with ambiguous requirements.
18. A time you helped a teammate.
19. A time you had to say no to a stakeholder.
20. Why data engineering? Why this company? Where do you see yourself in 3 years?

## Questions to ask them (always have three)
- What does a typical week look like for this team? How much is new work vs maintenance?
- How do you handle data incidents, and how often do they happen?
- What's the stack, and what are you changing in the next year?
- How is success measured for this role in the first 6 months?

## Rapid-fire
- Dict lookup average complexity? *O(1).*
- Sorting complexity? *O(n log n).*
- Structure for a sliding-window max? *Monotonic deque.*
- k smallest of a stream? *Max-heap of size k (negate values with heapq).*
- STAR's longest part? *Action.*
- First line of a failure story? *Own the mistake.*

---

**Next:** [15: Practice Plan and Checklist](15-practice-plan-and-checklist.md)

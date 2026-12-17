# Story: Found and fixed a silent revenue misallocation

Use for: ownership, debugging under pressure, working with stakeholders.
*Practice story based on this course's Chapter 23 lab. Replace it with a real one from your work or projects, and never present a lab as job experience.*

## Situation
In my FoodRun portfolio project, the daily revenue table feeds a dashboard that I had shared with two friends acting as the finance team. After I refactored the gold layer, one of them said revenue for one day looked about 20% high and two days later about 20% low.

## Task
I owned the pipeline end to end, so I had to find the cause, fix the history, and make sure it could not happen silently again.

## Action
First I asked exactly which metric and which days looked wrong, and what they were comparing against, so I didn't start editing code on a guess. Then I computed the same revenue at every layer: source, silver and gold. Source and silver agreed on every day, so I knew the bug was in the silver to gold step. I listed what had changed in that step and found my refactor from the same day. I checked which orders moved between days and saw that all of them were between midnight and 05:30 IST, which pointed straight at a UTC versus IST business date. I fixed the expression, rebuilt the three affected days, and verified that gold matched the source for every day. Then I wrote a short note for my friends saying which days changed, by how much, and why. Finally I added a unit test for the business date rule and a daily reconciliation check that compares gold and source for each day, because the weekly totals had been identical and a total-only check would never have caught it.

## Result
The 3 affected days were corrected within about 2 hours of the report, and the new per-day check has run on every load since then with 0 differences. The same check later caught a late file within minutes.

## Learned
I now walk the layers with numbers before reading any code, and I always reconcile per day as well as in total, because totals can hide errors that move between days.

# 16: Exercises

> Exercises 1–10 have code-checked answers in [project/solutions/solutions.py](project/solutions/solutions.py): run `python solutions/solutions.py`. The rest have model answers in [17-solutions.md](17-solutions.md). Data: the FoodRun app data from lesson 05.

## A. Product-analytics SQL (DuckDB)
1. Weekly active users per ISO week.
2. Per city: users, and the % who placed their first order within 7 days of signup (count users with no orders in the denominator).
3. How many sessions have `add_to_cart` with no `view_restaurant` before it? (A data-quality check on the event stream.)
4. Per platform: how many users placed their first order on their signup day?
5. Each user's longest streak of consecutive order days. Return users with a streak of 2 or more.
6. Restaurants whose revenue for 1–14 November beat 1–14 October by more than 10%. Why compare the same day range?
7. Per platform: the median number of days between a user's first and second order.
8. The peak order hour per city (break ties by the earlier hour).

## B. PySpark
9. Top 2 restaurants per city by number of orders, ties broken by lower `restaurant_id`.
10. Number of users per platform who never ordered (use a `left_anti` join).

## C. Product sense and metric diagnosis
11. Define a north-star metric, two supporting metrics and two guardrails for FoodRun's restaurant-partner app.
12. Weekly ordering users fell 6% in Hyderabad. List your first five checks in order.
13. An A/B test shows +4% conversion with p = 0.03, but variant B got 54% of users instead of 50%. What do you conclude?
14. Overall conversion fell from 18% to 16% while each platform's conversion went up. How is that possible? What would you show the product manager?

## D. Take-home
15. Extend the template in `takehome/template`: add a table `daily_restaurant_revenue(day, restaurant_id, orders, revenue)` with one test. Keep the grader at 100.
16. Copy the template, break three rubric items on purpose, and run the grader. Which items did it catch? Which important problems could it never catch?

## E. AI-assisted round
17. Write a plausible but wrong query for P14 (repeat purchase rate) of the kind an assistant might produce. Then write the check that catches it.
18. Pick any 2 problems. Ask an AI assistant to solve them, then verify the answers with `practice.py check`. Note every mistake it made.

## F. Getting the job
19. Rewrite three of your resume bullets using the formula from lesson 10. Each must have a number.
20. Write your answers to the recruiter screen questions in lesson 10 section 4, including your expected compensation, using lesson 14. Say them out loud, timed.

---

**Next:** [17: Solutions](17-solutions.md)

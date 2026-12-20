# 13: Mini Project: "The Dashboard Numbers Are Wrong"

> The scenario every data engineer meets: a stakeholder says a number is wrong. You'll walk it like a real incident: clarify, walk the layers, find the change, fix and restate, verify, and write the incident note. This is the capstone that uses the whole debugging method from lesson 01.

**Lab:** [project/labs/lab_12_wrong_dashboard_numbers.py](project/labs/lab_12_wrong_dashboard_numbers.py) · output [results/labs/lab_12_wrong_dashboard_numbers.txt](project/results/labs/lab_12_wrong_dashboard_numbers.txt)

---

## 1. The setup
A week of FoodRun payments flows source → bronze → silver (delivered only) → gold daily revenue by IST business date. A finance analyst writes: *"Revenue for 03-05 looks ~20% high and 03-07 ~20% low."*

## 2. Try it before reading on
Open the lab, read only sections 1–2, and write down your plan: what you'd ask, which queries you'd run, in what order. Then run it.

## 3. The walk-through
1. **Clarify:** which metric and filter, compared with what (the gateway report), since when (03-05 onward) → what changed around then?
2. **Walk the layers** with the same definition at each:
```
date               source       silver         gold
2026-03-04      3,003,928    3,003,928    3,003,928
2026-03-05      3,038,232    3,038,232    3,727,752   <- differs
2026-03-06      3,041,530    3,041,530    3,041,964   <- differs
2026-03-07      3,062,818    3,062,818    2,372,864   <- differs
```
   Source and silver agree, gold doesn't: the bug is in the silver → gold step.
3. **Narrow down:** the orders gold put on the wrong day are all between 00:00 and 05:30 IST. That's a UTC-vs-IST business date. A refactor on 03-06 changed the expression to `CAST(paid_at_utc AS DATE)`.
4. **Fix and restate** the affected days; verify gold equals the source for every day.
5. **Communicate** with a short incident note: what was wrong, the impact (totals right, daily split wrong), the fix and restatement time, prevention.

## 4. What made it findable, and what would have prevented it
- A clear layer structure with the same metric computable at each layer.
- Knowing what changed (deploy history).
- **Prevention:** a unit test for the business-date rule (00:30 IST belongs to the IST date); a **per-day** reconciliation of gold vs source (exercise 17 shows a total-only check would miss this completely, because totals were identical); code review checklists for time zones.

## 5. Extend it
- Hide a different bug (a join to a dimension with duplicate rows; a filter on `status = 'Delivered'`; a late partition) and have a friend find it with the same method.
- Turn the reconciliation into a scheduled check that alerts (Ch 20 monitors).
- Write the incident note for one of the other scenarios in this chapter.

## Rubric
| Level | Looks like |
|---|---|
| Weak | Starts editing SQL in gold before knowing which layer is wrong |
| OK | Finds the bug by reading code, fixes it |
| Strong | Clarifies, walks layers with numbers, links the change to the deploy, restates, verifies against source |
| Senior | All of that, plus the incident note, the missing test and reconciliation, and a conversation with finance about which numbers changed |

---

**Next:** [14: Exercises](14-exercises.md)

# More Scenarios 16: Facts Disappeared Because a Dimension Was Late

> "Revenue by restaurant is 4% lower than total revenue." New restaurants' orders arrived before their dimension rows, and an inner join dropped them.

**Lab:** [../project/labs/more_16_late_arriving_dimension.py](../project/labs/more_16_late_arriving_dimension.py) · output [../project/results/more/more_16_late_arriving_dimension.txt](../project/results/more/more_16_late_arriving_dimension.txt)

---

## 1. The reproduction
```
orders total 4,000,000; inner join to dimension 3,840,000  (4% missing)
known restaurants: 9,600 orders, 3,840,000
unknown member (-1): 400 orders, 160,000
after the dimension arrives and unknowns are re-keyed: 0 rows still unknown; totals match: True
```

## 2. The answer
- **Diagnose:** anti-join facts to the dimension; count orphans by day and key.
- **Fix:** LEFT JOIN with an "unknown" member (-1) so totals stay right; re-key unknowns when the dimension catches up (a scheduled reprocessing step); or create an inferred dimension row from the fact and fill attributes later.
- **Prevent:** a test that fact totals equal joined totals; alert when unknowns stay above zero for more than a day; onboard dimension data before transactional data where possible. (Ch 4 L07 covers SCD handling of the inferred row.)

## Check yourself
1. Why must facts never be dropped by a join?
2. Two ways to handle a late dimension.
3. Which test catches this automatically?

# More Scenarios 14: A Bad Deploy Wrote Wrong Data

> "Since the 10:00 release, amounts are 100× too high." Roll back the code and the data, then repair what was built on it.

**Lab:** [../project/labs/more_14_roll_back_bad_deploy.py](../project/labs/more_14_roll_back_bad_deploy.py) · output [../project/results/more/more_14_roll_back_bad_deploy.txt](../project/results/more/more_14_roll_back_bad_deploy.txt)

---

## 1. The reproduction
```
history: [(0, 'WRITE'), (1, 'WRITE'), (2, 'WRITE')]
total now (wrong): 4,590,000
after RESTORE to version 1: 90,000
after re-running 10:00 with fixed code: 135,000
```

## 2. The answer
- **Contain:** roll back the code (or disable the job); stop downstream refreshes; annotate dashboards.
- **Diagnose:** which commits came from the bad version (table history shows job ids and times); which downstream tables read them (lineage).
- **Fix:** `RESTORE TABLE ... TO VERSION AS OF 1` (Delta) or roll back to a snapshot (Iceberg); re-run the window with fixed code; rebuild downstream tables for the window.
- **Prevent:** tests with known-answer fixtures in CI; write–audit–publish (write to a branch or staging table, run checks, then publish, Ch 31); canary runs comparing new vs old outputs; enough time-travel retention to roll back.

## Check yourself
1. Why is RESTORE safe to audit later?
2. What else must be rebuilt after restoring the table?
3. Which pattern would have stopped the bad data reaching the gold table?

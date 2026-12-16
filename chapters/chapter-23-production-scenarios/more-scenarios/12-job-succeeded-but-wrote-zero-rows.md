# More Scenarios 12: The Job Succeeded but Wrote Zero Rows

> Exit code 0 means the code ran, not that the data is right. Volume checks catch empty, partial and doubled loads.

**Lab:** [../project/labs/more_12_success_but_zero_rows.py](../project/labs/more_12_success_but_zero_rows.py) · output [../project/results/more/more_12_success_but_zero_rows.txt](../project/results/more/more_12_success_but_zero_rows.txt)

---

## 1. The reproduction
```
7-day median 409,600, MAD 7,600
normal                       rows   404,900  robust z     -0.4  PASS
source export was empty      rows         0  robust z    -36.4  FAIL -> block downstream, page owner
one region's file missing    rows   246,000  robust z    -14.5  FAIL -> block downstream, page owner
duplicate file loaded twice  rows   812,400  robust z     35.7  FAIL -> block downstream, page owner
```

## 2. The answer
- **Diagnose:** source file sizes/manifests, listing of what was read (empty folder? wrong date path? time zone shift?), filter conditions (a parameter defaulting to the wrong date).
- **Fix:** reload the correct input idempotently; downstream reruns.
- **Prevent:** row-count checks against history (median and MAD are robust to outliers; compare same weekday at scale); manifest files with expected counts from the producer; "zero rows" always a failure unless the date is a known holiday; checks wired to fail the task so downstream waits (Ch 20, Great Expectations/Soda/dbt tests).

## Check yourself
1. Why use median and MAD instead of mean and standard deviation?
2. Three causes of a successful zero-row load.
3. What should happen downstream when the check fails?

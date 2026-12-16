# More Scenarios 11: Revenue Dropped, but Every Job Is Green

> "Revenue fell 30% overnight. The pipeline succeeded." An upstream team renamed a column; the load filled the old column with NULLs.

**Lab:** [../project/labs/more_11_silent_schema_change.py](../project/labs/more_11_silent_schema_change.py) · output [../project/results/more/more_11_silent_schema_change.txt](../project/results/more/more_11_silent_schema_change.txt)

---

## 1. The reproduction
```
day 1: revenue    6,728,709  checks: PASS
day 2: revenue    6,706,981  checks: PASS
day 3: revenue    4,718,704  checks: FAIL -> quarantine batch: amount null rate 30.0%; unexpected columns ['order_amount']
```

## 2. The answer
- **Clarify:** real business drop (an outage, a festival ending) or data? Compare with the source system's own totals.
- **Contain:** mark the day as suspect; stop downstream refreshes.
- **Diagnose:** null rates and distributions per column vs previous days; schema diff of the incoming files; upstream release notes.
- **Fix:** map the renamed column (`coalesce(order_amount, amount)`), reload the day, agree the change with the producer.
- **Prevent:** data contracts checked in the producer's CI; schema registry with compatibility rules (Kafka); checks that **fail** the load (null rate, volume, distribution); schema-on-read with an explicit column list instead of "load whatever arrives". (Ch 23 lesson 03 covers schema evolution mechanics.)

## Check yourself
1. Why didn't the job fail?
2. Which two checks caught it?
3. Who should have caught it first?

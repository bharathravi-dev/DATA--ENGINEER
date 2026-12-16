# More Scenarios 15: The Dashboard Shows Yesterday's Data

> "The ops dashboard says 0 orders since 06:00." Usually nothing is broken loudly: a job didn't run, a refresh failed, or a cache is serving old data.

---

## 1. Walk the chain backwards
```
dashboard  ─ cache/extract refreshed?      (BI refresh history, Power BI/Tableau extract status)
semantic   ─ model/dataset refreshed?
gold table ─ max(updated_at) / last commit? (DESCRIBE HISTORY, INFORMATION_SCHEMA last_altered)
pipeline   ─ last successful run? skipped? (orchestrator)
source     ─ did new data arrive?          (landing folder, Kafka offsets, CDC lag)
```
Stop at the first stage whose timestamp is old: that's where to dig.

## 2. The answer
- **Contain:** banner on the dashboard ("data as of 06:00"); notify users.
- **Fix:** rerun the stalled stage; refresh downstream in order.
- **Prevent:** freshness SLAs per table (`max(event_time)` within N minutes) checked by the platform (dbt `source freshness`, Soda, Monte Carlo-style monitors); "data as of" timestamps on every dashboard; alerts to the owning team, not only to a shared channel.

## Check yourself
1. Why walk the chain backwards?
2. What freshness metric would you use for a streaming table?
3. Why show "data as of" on dashboards?

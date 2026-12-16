# More Scenarios 08: The Source API Rate-Limits Us

> "The nightly pull from the partner's API fails at page 70 with 429s and starts again from page 1." APIs are slow, limited and flaky; extract jobs must pace, retry and resume.

**Lab:** [../project/labs/more_08_api_rate_limits.py](../project/labs/more_08_api_rate_limits.py) · output [../project/results/more/more_08_api_rate_limits.txt](../project/results/more/more_08_api_rate_limits.txt)

---

## 1. The reproduction
```
naive loop:              250 rows, status: gave up after repeated 429s
paced, run 1:           3450 rows, status: crashed at page 70
paced, rerun resumes:   6000 rows, status: ok; total calls 133, 429s 13, simulated time 37s
```

## 2. The answer
- **Clarify:** the documented limits (requests/s, per day), pagination type (page, cursor), whether incremental filters exist (`updated_since`).
- **Contain:** stop hammering the API (you may get blocked); tell consumers data is late.
- **Diagnose:** response codes and headers (`Retry-After`, `X-RateLimit-Remaining`); how many calls a run makes; whether other jobs share the same key.
- **Fix:** pace below the limit; honour `Retry-After` with exponential backoff and jitter; checkpoint the cursor after each committed page so reruns resume; land raw pages to staging before transforming.
- **Prevent:** incremental extracts; one shared client with a rate limiter per API key; alerts on 429 rate; ask the partner for bulk exports or webhooks.

## 3. Follow-ups
- *"Data changes while we paginate."* Cursor-based pagination with a fixed snapshot time; or extract by `updated_at` window and dedupe on key.
- *"The API has no incremental filter."* Full pull on a slower schedule plus change detection by hashing rows.

## Check yourself
1. What must be saved after each page, and why?
2. How do `Retry-After` and backoff work together?
3. Two ways to reduce the number of calls.

# 05: Ingesting a REST API

> APIs are the most common "small" source and the most common source of silent gaps. Get four things right: authentication, paging, retries and the watermark.

**Code:** [project/pipeline/ingest_api.py](project/pipeline/ingest_api.py), server: [project/source/ratings_api.py](project/source/ratings_api.py).

---

## 1. The loop
```python
while page:
    for attempt in range(max_retries + 1):
        r = s.get(f"{base}/v1/ratings", params={"updated_since": since, "until": until, "page": page})
        if r.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
            time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))   # obey the server, else back off
            continue
        r.raise_for_status()                                                # 401/404: don't retry, fail
        break
    out.extend(r.json()["data"]); page = r.json()["next_page"]
```
| Concern | Rule |
|---|---|
| Auth | Token from the environment (`RATINGS_API_TOKEN`), filled by a secret store. Never in code or logs |
| Retry what's temporary | 429 and 5xx: retry with `Retry-After` or exponential backoff. 4xx: fail fast |
| Paging | Follow `next_page` (or a cursor) until it's empty; don't guess the count |
| Bounded window | Ask `updated_since … until`, so results don't shift while you page |

## 2. Watermark with overlap
```
high_water (stored) = newest rated_at we have safely written
next request        = updated_since = high_water − 1 hour,  until = run time
```
- The **overlap** catches records that arrive late with older timestamps. It creates duplicates on purpose; silver dedupes by `rating_id`.
- The watermark moves **after** the Delta write succeeds. A crash means re-fetching, never skipping.

From the run:
```
bronze_api ok  fetched=95,  retries=0, high_water=2026-12-03T20:11:26+00:00, asked_since=2026-12-02T19:16:36+00:00
bronze_api ok  fetched=106, retries=1, ...      ← a 429 on page 2, waited 1 s, carried on
```

## 3. The outage drill
With the API stopped, `bronze_api` fails 3 times, alerts, and leaves the watermark alone. After a restart, the rerun asks from the same watermark and gets everything (lesson 12 shows the output).

## 4. At scale
| Need | Approach |
|---|---|
| Millions of records | Parallelise by partition key (date ranges, ids), respect the rate limit with a token bucket |
| Webhooks instead of polling | Receive into a queue (Kafka/SQS), then treat like events |
| Managed connectors | Fivetran, Airbyte, ADF, AppFlow handle common SaaS APIs; you still own the watermark semantics |

## Check yourself
1. Why retry 429 but not 401?
2. What goes wrong if the watermark is saved before the write?
3. Why bound the request with `until`?

---

**Next:** [06: Silver: CDC to Current State, SCD2, Dedupe and Quarantine](06-silver-cdc-merge-scd2.md)

# 05: Reading REST APIs: Pagination, Auth, Rate Limits, Retries

> Many sources aren't files or databases: SaaS tools, partners and internal services expose **REST APIs**. They return JSON in pages, need a token, limit how fast you call, and fail now and then. This lesson builds a client that handles all four against a local mock API that behaves like a real one.

## What you'll learn
- Auth headers and where tokens come from
- Cursor vs page-number vs offset pagination
- Rate limits (HTTP 429, `Retry-After`) and transient errors (5xx): retry with exponential backoff and jitter
- What not to retry

**Code:** [project/api/mock_partner_api.py](project/api/mock_partner_api.py) (the API) · [project/api/client.py](project/api/client.py) (the client) · **Lab:** [project/labs/lab_05_rest_api.py](project/labs/lab_05_rest_api.py) · output in [results/labs/lab_05_rest_api.txt](project/results/labs/lab_05_rest_api.txt)

---

## 1. The API we're reading
FoodRun buys restaurant ratings from a made-up partner, "RateMyPlate":
```
GET /v1/ratings?updated_since=<ts>&limit=<n>&cursor=<token>   -> {"data": [...], "next_cursor": "..." | null}
GET /v1/ratings?page=<n>&limit=<n>                            -> {"data": [...], "page": n, "total_pages": N}
Authorization: Bearer <token>            required, else 401
max 20 requests/second                   else 429 + Retry-After
limit capped at 500 rows per page
```
Start it yourself with `python api/mock_partner_api.py` and try `curl -H "Authorization: Bearer test-token-123" "localhost:8765/v1/ratings?limit=2"`.

## 2. Authentication
```
APIError: 401 for http://127.0.0.1:43547/v1/ratings?limit=1: b'{"error...
```
- Common schemes: **API key** header, **Bearer token** (often OAuth2 client-credentials: exchange a client id/secret for a short-lived token, refresh before it expires), basic auth, signed requests (AWS SigV4).
- Tokens come from a **secret store**: Databricks secret scopes (`dbutils.secrets.get`), AWS Secrets Manager, Azure Key Vault, GCP Secret Manager, or environment variables injected by the orchestrator. Never in code, notebooks, or Git (the mock's hard-coded token is for the lab only).
- **401/403 are not retried**: a wrong token won't become right. Fail fast and alert.

## 3. Pagination
```
pages=13 rows=2500 unique ids=2500 requests=13
limit=5000 is capped by the server at 500: 500 rows returned
```
| Style | How | Parallel? | Watch out |
|---|---|---|---|
| **Cursor** (`next_cursor`, `after`, link header) | Server returns a token for the next page | No: each page needs the previous one | The safest: stable even when data changes during the read |
| **Page number** (`page=3`) | You ask for page N | Yes (lesson 06) | Rows inserted during the read shift pages: duplicates or gaps |
| **Offset** (`offset=400&limit=200`) | Skip N rows | Yes | Same shifting problem; slow on big offsets server-side |
| **Time window** (`updated_since` / `until`) | Ask for a time slice | Yes, by slicing time | Needs reliable timestamps; basis for incremental loads (lesson 07) |

Always stop on the API's own signal (`next_cursor` null, empty page, `page == total_pages`), check what the server really returns for `limit` (it may cap it silently, as here), and log pages and rows fetched.

## 4. Rate limits and transient failures
```
no retries: failed after 6 requests -> 429 for http://127.0.0.1:33211/v1/ratings?lim...
with retries: rows=2500 requests=35 retries=10 waited=6.4s wall=6.5s
server saw status codes: {200: 30, 429: 6, 503: 5}
```
The client's rules (see `Client.get`):
| Response | Action |
|---|---|
| 2xx | Done |
| **429** | Wait `Retry-After` seconds if given, else back off; retry |
| **500, 502, 503, 504**, timeouts, connection reset | Exponential backoff `base × 2^attempt` + random **jitter**; retry up to N times |
| 400, 401, 403, 404, 422 | Don't retry: raise with the response body |

Why jitter: when 50 workers all back off by exactly 1, 2, 4 seconds, they retry in sync and hit the limit together again. Also set a **timeout** on every request (a hung connection otherwise hangs the job forever) and a **maximum total time**. In real code, `requests` + `urllib3.Retry` or `tenacity` give you the same behaviour; the lab uses only the standard library so it also runs inside Spark executors without installs.

Be a polite client: respect documented limits proactively (a token bucket on your side), use the biggest page size allowed, ask for only the fields you need, and use `updated_since` instead of full pulls.

## 5. Where this code runs
For most APIs the volume is small (thousands to a few million rows a day), so the **driver** fetches the pages and Spark only handles the result (lesson 06). Distributing calls across executors helps when you need many independent calls (one per id, or page-numbered pages) and the API allows the concurrency.

## Try it
1. Start the mock API with `rate=2` and run the client with `max_retries=0`, then 8. How many requests did each need?
2. Add a `max_total_seconds` to `Client` that gives up after, say, 30 s of waiting.
3. Change `iter_ratings` to also stop if a page comes back empty even when `next_cursor` is set (some APIs do that).

## Key takeaways
- Token from a secret store; 401/403 fail fast.
- Follow the API's pagination signal; cursor pagination is the safest.
- Retry 429 and 5xx with backoff + jitter + `Retry-After`; set timeouts; never retry client errors.

Next: [06: API JSON to DataFrames](06-api-json-to-dataframes.md)

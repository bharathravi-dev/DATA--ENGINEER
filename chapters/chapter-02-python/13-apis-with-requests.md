# 13: Working with APIs (requests) ⭐

> API ingestion is one of the most common data engineering tasks: pull data from SaaS tools (Salesforce, Shopify, Stripe, HubSpot), internal microservices or public data sources, then land it in Bronze. Interviewers love asking "how would you ingest data from a paginated, rate-limited API?"

## What you'll learn
- HTTP basics: methods, status codes, headers, query parameters, JSON bodies
- The `requests` library: GET/POST, timeouts, sessions
- Authentication: API keys, bearer tokens, OAuth2 client credentials
- ⭐ Pagination patterns: page number, offset, cursor, `next` link
- Rate limits (HTTP 429), retries with backoff
- Incremental API loads with a watermark
- Saving raw responses to the lake (Bronze), and testing API code without the network

> `requests` is a third-party package: `pip install requests`. The examples marked "network" need internet access. The pagination logic is demonstrated offline using the files in `practice-data/`.

---

## 1. HTTP in 2 minutes

```
CLIENT (your script)                                   SERVER (API)
  GET https://api.shop.com/v1/orders?status=DELIVERED&page=2
  Headers: Authorization: Bearer <token>, Accept: application/json
                         ───────────────────────────────►
                         ◄───────────────────────────────
  Status: 200 OK
  Headers: Content-Type: application/json, X-RateLimit-Remaining: 99
  Body: {"data": [...], "page": 2, "total_pages": 5}
```
| Method | Meaning |
|---|---|
| `GET` | Read data (what ingestion mostly uses) |
| `POST` | Create / submit (also used by search APIs with large filters) |
| `PUT` / `PATCH` | Replace / partially update |
| `DELETE` | Delete |

| Status | Meaning | What your code should do |
|---|---|---|
| **200** OK, 201 Created, 204 No Content | Success | Process |
| 301/302 | Redirect | requests follows automatically |
| **400** Bad Request | Your request is wrong | Fix the code; **don't retry** |
| **401** Unauthorized / **403** Forbidden | Bad or expired credentials, missing permission | Refresh the token once, else fail |
| **404** Not Found | Wrong URL or resource | Fail (or skip, if expected) |
| **429** Too Many Requests | Rate limited | **Wait (honour `Retry-After`) and retry** |
| **500 / 502 / 503 / 504** | Server-side or temporary | **Retry with backoff** |

---

## 2. requests basics (network)

```python
import requests

resp = requests.get(
    "https://jsonplaceholder.typicode.com/posts",     # a free public test API
    params={"userId": 1},                             # → ?userId=1 (requests encodes it for you)
    headers={"Accept": "application/json"},
    timeout=(5, 30),                                  # ⚠️ ALWAYS set a timeout (connect, read) in seconds
)
print(resp.status_code)            # 200
print(resp.url)                    # https://jsonplaceholder.typicode.com/posts?userId=1
print(resp.headers["Content-Type"])
resp.raise_for_status()            # raises requests.HTTPError for 4xx/5xx
posts = resp.json()                # parse the JSON body → list/dict
print(len(posts), posts[0]["title"])

# POST with a JSON body
r = requests.post("https://jsonplaceholder.typicode.com/posts",
                  json={"title": "hello", "userId": 1}, timeout=10)
print(r.status_code, r.json())     # 201 {...}
```
> **Without `timeout`, a hung server can block your pipeline forever.** It's the most common requests bug in production.

### Sessions: reuse connections and headers
```python
session = requests.Session()
session.headers.update({"Accept": "application/json", "User-Agent": "orders-etl/1.0"})
# Every call through `session` reuses the TCP connection (faster) and sends these headers
r = session.get("https://api.example.com/v1/orders", params={"page": 1}, timeout=30)
```

---

## 3. Authentication

```python
import os, requests

# 1) API key in a header (common) — read it from env / a secret manager, NEVER hard-code it
headers = {"X-API-Key": os.environ["SHOP_API_KEY"]}

# 2) Bearer token
headers = {"Authorization": f"Bearer {os.environ['SHOP_TOKEN']}"}

# 3) Basic auth
requests.get(url, auth=(os.environ["API_USER"], os.environ["API_PASSWORD"]), timeout=30)

# 4) OAuth2 client credentials: exchange a client id/secret for a short-lived access token
def get_token() -> str:
    r = requests.post(
        "https://auth.example.com/oauth/token",
        data={"grant_type": "client_credentials",
              "client_id": os.environ["CLIENT_ID"],
              "client_secret": os.environ["CLIENT_SECRET"]},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]       # usually expires in ~1 hour: refresh on 401
```
In Databricks: `dbutils.secrets.get("api-scope", "shop-token")`. Never print tokens or log request headers.

---

## 4. ⭐ Pagination

APIs return large result sets **one page at a time**. The four common styles:
| Style | Request | How you know it's finished |
|---|---|---|
| Page number | `?page=3&per_page=100` | `page > total_pages`, or an empty page |
| Offset / limit | `?offset=200&limit=100` | Fewer than `limit` rows returned |
| **Cursor / token** | `?cursor=eyJpZCI6...` | No `next_cursor` in the response |
| Next link | Follow `response["next"]` or the `Link` header | `next` is null |

Cursor pagination is the most reliable for big or changing datasets: with offsets, records inserted during the extraction cause rows to be skipped or duplicated.

### Testable design: separate fetching from paging logic
We pass the **fetch function** in as a parameter. In production it calls requests; in tests (and here) it reads local files.
```python
>>> import json
>>> def fetch_page_from_file(page):
...     """Stand-in for an HTTP call: returns the parsed JSON body for one page."""
...     with open(f"practice-data/api_orders_page{page}.json", encoding="utf-8") as f:
...         return json.load(f)
...
>>> def paginate(fetch_page, start_page=1, max_pages=1000):
...     """Yield records from a page-numbered API until the last page."""
...     page = start_page
...     while page <= max_pages:                  # a safety limit, so a bug can't loop forever
...         body = fetch_page(page)
...         records = body.get("data", [])
...         if not records:
...             break
...         yield from records
...         if page >= body.get("total_pages", page):
...             break
...         page += 1
...
>>> orders = list(paginate(fetch_page_from_file))
>>> len(orders), orders[-1]
(8, {'order_id': 8, 'customer_id': 3, 'amount': 12800, 'status': 'DELIVERED'})
```

### The real version (network)
```python
import requests

def make_fetcher(session: requests.Session, base_url: str, per_page: int = 100):
    def fetch_page(page: int) -> dict:
        r = session.get(f"{base_url}/orders", params={"page": page, "per_page": per_page}, timeout=30)
        r.raise_for_status()
        return r.json()
    return fetch_page

# orders = list(paginate(make_fetcher(session, "https://api.example.com/v1")))
```

### Cursor-style pagination
```python
>>> def paginate_cursor(fetch, max_calls=1000):
...     cursor, calls = None, 0
...     while calls < max_calls:
...         body = fetch(cursor)
...         calls += 1
...         yield from body["items"]
...         cursor = body.get("next_cursor")
...         if not cursor:
...             break
...
>>> fake_pages = {None: {"items": [1, 2], "next_cursor": "c2"},
...               "c2": {"items": [3, 4], "next_cursor": "c3"},
...               "c3": {"items": [5], "next_cursor": None}}
>>> list(paginate_cursor(lambda c: fake_pages[c]))
[1, 2, 3, 4, 5]
```

---

## 5. Rate limits & retries

### Option A: built-in retries with urllib3's Retry (recommended)
```python
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

def build_session() -> requests.Session:
    retry = Retry(
        total=5,
        backoff_factor=1,                          # sleeps of 1, 2, 4, 8… seconds between attempts
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],                   # only retry idempotent requests
        respect_retry_after_header=True,           # honour the server's Retry-After on 429/503
    )
    s = requests.Session()
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s
```

### Option B: handle 429 yourself
```python
import time, requests

def get_with_rate_limit(session, url, params, max_attempts=5):
    for attempt in range(1, max_attempts + 1):
        r = session.get(url, params=params, timeout=30)
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", 2 ** attempt))
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"rate limited after {max_attempts} attempts: {url}")
```

### Be polite: throttle proactively
If the API allows 10 requests/second, add `time.sleep(0.1)` between calls, or use a token bucket. Many APIs return `X-RateLimit-Remaining`; slow down when it gets low.

---

## 6. Incremental loads with a watermark

Don't download the full history every day. Ask only for what changed:
```
Run on 2026-03-02:
 1. Read the last watermark from state storage → 2026-03-01T00:00:00Z
 2. GET /orders?updated_since=2026-03-01T00:00:00Z   (minus a small overlap window)
 3. Land the raw pages in Bronze
 4. MERGE into Silver on order_id (idempotent: overlaps are harmless)
 5. Save the new watermark = max(updated_at) seen  ← ONLY after a successful load
```
```python
import json
from pathlib import Path

STATE = Path("state/orders_watermark.json")

def read_watermark(default="1970-01-01T00:00:00Z") -> str:
    return json.loads(STATE.read_text())["updated_since"] if STATE.exists() else default

def save_watermark(value: str) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"updated_since": value}))
```
In production, the watermark lives in a control table (Delta or a database), not a local file.

---

## 7. Landing raw responses in the lake (Bronze)

**Save the raw response first, then transform.** If your parsing logic has a bug, you can reprocess from the raw data without calling the API again.
```python
import gzip, json
from datetime import datetime, timezone
from pathlib import Path

def land_raw(records: list[dict], source: str, run_ts: datetime, root="lake/bronze") -> Path:
    path = (Path(root) / source / f"ingest_date={run_ts:%Y-%m-%d}"
            / f"{source}_{run_ts:%Y%m%dT%H%M%S}.jsonl.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps({**rec, "_ingested_at": run_ts.isoformat(), "_source": source}) + "\n")
    return path

# land_raw(orders, "shop_orders", datetime.now(timezone.utc))
# → lake/bronze/shop_orders/ingest_date=2026-03-02/shop_orders_20260302T013000.jsonl.gz
```
Adding **metadata columns** (`_ingested_at`, `_source`, `_run_id`) helps lineage and debugging. In Databricks, you'd write to a Volume or cloud storage path and let **Auto Loader** pick the files up into a Bronze Delta table.

---

## 8. Testing API code without the network

1. **Inject the fetch function** (as above) and pass a fake one in tests.
2. **Mock** `requests` with `unittest.mock` (file 16):
```python
from unittest.mock import Mock, patch

def test_fetch_page_parses_json():
    fake = Mock(status_code=200)
    fake.json.return_value = {"data": [{"order_id": 1}], "total_pages": 1}
    fake.raise_for_status.return_value = None
    with patch("requests.Session.get", return_value=fake):
        session = requests.Session()
        fetch = make_fetcher(session, "https://api.example.com/v1")
        assert fetch(1)["data"][0]["order_id"] == 1
```
3. Libraries: `responses` and `requests-mock` (fake HTTP responses), `vcrpy` (record and replay real responses).

---

## 9. Async / parallel requests (preview)
Calling 10,000 endpoints one by one is slow because you're waiting on the network. Options (file 17):
- `concurrent.futures.ThreadPoolExecutor(max_workers=10)` with requests: simple and effective for I/O
- `asyncio` + `httpx` / `aiohttp`: thousands of concurrent requests
- **Respect the rate limits** either way. Parallelism makes it easy to get banned.

---

## In PySpark / Databricks
- API calls run on the **driver** in normal Python code. That's fine for most APIs (they're rate-limited anyway).
- For massive fan-out (e.g. 1M ids to look up), you can call the API inside `mapPartitions` (one session per partition), with care for rate limits.
- The typical design: an **ingestion job** in Python lands JSON files → **Auto Loader** reads them into Bronze Delta → Spark transforms them to Silver/Gold.
- Schedule it with Databricks Workflows or Airflow, passing `run_date` / watermark parameters.

## Common mistakes
1. No `timeout`
2. Not calling `raise_for_status()`, so an error page gets parsed as data
3. Hard-coded API keys
4. Retrying 400/401/404 errors, or retrying without backoff
5. Infinite pagination loops (no stop condition or max pages)
6. Offset pagination on data that changes during extraction (missed or duplicate rows)
7. Updating the watermark before the load succeeds
8. Transforming without keeping the raw response

## Interview questions
1. How would you ingest data from a paginated REST API with rate limits?
2. Which HTTP status codes should you retry?
3. What is exponential backoff? Why add jitter?
4. Cursor vs offset pagination?
5. How do you make API ingestion incremental and idempotent?
6. How do you store API credentials safely?
7. How do you test code that calls an external API?
8. Why land the raw JSON before transforming it?

## Try it yourself (answers in [20-solutions.md](20-solutions.md#13-apis-with-requests))
1. Using `paginate(fetch_page_from_file)`, compute the total amount per status across all pages.
2. Write `paginate_offset(fetch, limit)` for an offset/limit API, and test it with a fake `fetch(offset, limit)` that slices a list of 10 items.
3. (Network) Fetch `https://jsonplaceholder.typicode.com/todos`, count the completed vs pending todos per `userId`, and save the raw response as JSONL.
4. Write `should_retry(status_code)`, returning True for 429 and 5xx and False otherwise.
5. Extend `land_raw` to also write a small `_manifest.json` with the record count and the run timestamp.

**Next:** [14-databases-from-python.md](14-databases-from-python.md)

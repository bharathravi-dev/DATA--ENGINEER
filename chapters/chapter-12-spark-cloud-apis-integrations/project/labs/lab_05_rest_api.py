"""Lab 05: read a paginated, authenticated, rate-limited REST API, the right way.

Starts the local mock partner API (api/mock_partner_api.py) in a background thread, then:
  1. no token -> 401 (fails fast, never retried)
  2. cursor pagination with the driver
  3. rate limit (429) and server errors (503) handled by retry + backoff + Retry-After
  4. page-number pagination fetched in PARALLEL by Spark executors (mapPartitions), and why to cap parallelism
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api.mock_partner_api import PartnerAPI, TOKEN  # noqa: E402
from api.client import Client, APIError  # noqa: E402
from common import get_spark  # noqa: E402

api = PartnerAPI(rate=1000).start()

print("== 1. Auth: a wrong token is a 401, and 401 is NOT retried ==")
try:
    Client(api.base_url, "wrong-token").get("/v1/ratings", {"limit": 1})
except APIError as e:
    print(f"    APIError: {str(e)[:60]}...")

print("\n== 2. Cursor pagination (follow next_cursor until it is null) ==")
c = Client(api.base_url, TOKEN)
pages = list(c.iter_ratings(limit=200))
rows = [r for p in pages for r in p]
print(f"    pages={len(pages)} rows={len(rows)} unique ids={len({r['restaurant_id'] for r in rows})} requests={c.stats['requests']}")
print(f"    first row: {rows[0]}")
print(f"    limit=5000 is capped by the server at {api.max_limit}: {len(c.get('/v1/ratings', {'limit': 5000})['data'])} rows returned")
api.stop()

print("\n== 3. Rate limit (5 req/s) and every 7th call failing with 503 ==")
api = PartnerAPI(rate=5, fail_every=7).start()
naive = Client(api.base_url, TOKEN, max_retries=0)
try:
    for _ in naive.iter_ratings(limit=100):
        pass
except APIError as e:
    print(f"    no retries: failed after {naive.stats['requests']} requests -> {str(e)[:45]}...")
time.sleep(1.1)
c = Client(api.base_url, TOKEN, max_retries=6, backoff=0.2)
t0 = time.time()
rows = [r for p in c.iter_ratings(limit=100) for r in p]
print(f"    with retries: rows={len(rows)} requests={c.stats['requests']} retries={c.stats['retries']} waited={c.stats['waited_s']:.1f}s wall={time.time()-t0:.1f}s")
print(f"    server saw status codes: {dict(sorted(api.status_counts.items()))}")
api.stop()

print("\n== 4. Page-number pagination fetched by Spark executors in parallel (100 ms per call) ==")
api = PartnerAPI(rate=1000, latency=0.1).start()
spark = get_spark("ch12-lab05")
total = Client(api.base_url, TOKEN).get("/v1/ratings", {"page": 1, "limit": 100})["total_pages"]
BASE = api.base_url


def fetch_pages(page_numbers):
    # runs on executors: import inside, build one client per partition (not per row)
    import sys as _s
    _s.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from api.client import Client as C
    cl = C(BASE, TOKEN)
    for p in page_numbers:
        for r in cl.get("/v1/ratings", {"page": p, "limit": 100})["data"]:
            yield (r["restaurant_id"], float(r["rating"]), int(r["review_count"]), r["tags"], r["updated_at"])


schema = "restaurant_id INT, rating DOUBLE, review_count INT, tags ARRAY<STRING>, updated_at STRING"
spark.createDataFrame(spark.sparkContext.parallelize(range(1, 3), 2).mapPartitions(fetch_pages), schema).count()  # warm-up: start Python workers
for parts in [1, 4]:
    calls0 = api.calls
    t0 = time.time()
    df = spark.createDataFrame(spark.sparkContext.parallelize(range(1, total + 1), parts).mapPartitions(fetch_pages), schema)
    n = df.count()
    print(f"    {parts} partition(s): {total} pages -> {n} rows in {time.time()-t0:.2f}s ({api.calls - calls0} API calls)")
df.printSchema()
print("    Cap parallelism to what the API allows: 4 partitions = up to 4 concurrent callers. 400 partitions would be")
print("    a self-made DDoS and a 429 storm. Cursor pagination can't be parallelised like this (each page needs the previous one).")
spark.stop()
api.stop()

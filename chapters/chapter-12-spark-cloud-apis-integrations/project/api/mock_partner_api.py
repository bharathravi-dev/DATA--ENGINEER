"""A small local REST API that behaves like a real partner API.

FoodRun buys restaurant ratings from a (made-up) partner, "RateMyPlate". Their API:
  GET /v1/ratings?updated_since=<ISO ts>&limit=<n>&cursor=<token>   cursor pagination, sorted by (updated_at, restaurant_id)
  GET /v1/ratings?page=<n>&limit=<n>                                 page-number pagination (lets you fetch pages in parallel)
  GET /v1/restaurants/<id>/menu                                      one call per restaurant
Rules, like most real APIs:
  - Authorization: Bearer <token> is required (401 otherwise).
  - Rate limit: at most RATE requests per second per client; above it -> 429 with a Retry-After header.
  - latency=S adds S seconds per request (real APIs are 50-500 ms away).
  - fail_every=N makes every Nth request return 503 (to test retries).
The data lives in memory; advance_day() changes some ratings and adds new restaurants to simulate time passing.
"""
import json
import random
import threading
import time
import base64
import datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

TOKEN = "test-token-123"   # in real life: from a secret store, never in code


class PartnerData:
    def __init__(self, n_restaurants=2_500, seed=11, start=dt.datetime(2026, 3, 1, 6, 0)):
        self.rng = random.Random(seed)
        self.clock = start
        self.rows = {}
        for rid in range(1, n_restaurants + 1):
            self._upsert(rid)

    def _upsert(self, rid):
        self.clock += dt.timedelta(seconds=1)
        old = self.rows.get(rid)
        self.rows[rid] = {
            "restaurant_id": rid,
            "rating": round(self.rng.uniform(2.5, 5.0), 1),
            "review_count": (old["review_count"] if old else 0) + self.rng.randint(1, 40),
            "tags": self.rng.sample(["veg", "spicy", "late-night", "budget", "premium", "family"], 2),
            "updated_at": self.clock.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    def advance_day(self, changed=300, new=50):
        """Next day: `changed` existing restaurants get new ratings, `new` restaurants appear."""
        self.clock = (self.clock + dt.timedelta(days=1)).replace(hour=6, minute=0, second=0)
        for rid in self.rng.sample(sorted(self.rows), changed):
            self._upsert(rid)
        top = max(self.rows)
        for rid in range(top + 1, top + 1 + new):
            self._upsert(rid)

    def late_update(self, rid, seconds_back):
        """An update that shows up with an OLD timestamp (clock skew, a slow replica, a delayed batch on their side)."""
        ts = dt.datetime.strptime(self.rows[rid]["updated_at"], "%Y-%m-%dT%H:%M:%SZ")
        latest = max(dt.datetime.strptime(r["updated_at"], "%Y-%m-%dT%H:%M:%SZ") for r in self.rows.values())
        self.rows[rid] = dict(self.rows[rid], rating=1.0, review_count=self.rows[rid]["review_count"] + 1,
                              updated_at=(latest - dt.timedelta(seconds=seconds_back)).strftime("%Y-%m-%dT%H:%M:%SZ"))

    def sorted_rows(self):
        return sorted(self.rows.values(), key=lambda r: (r["updated_at"], r["restaurant_id"]))


def _encode_cursor(row):
    return base64.urlsafe_b64encode(f'{row["updated_at"]}|{row["restaurant_id"]}'.encode()).decode()


def _decode_cursor(tok):
    ts, rid = base64.urlsafe_b64decode(tok.encode()).decode().split("|")
    return ts, int(rid)


class PartnerAPI:
    def __init__(self, data=None, port=0, rate=20, fail_every=0, max_limit=500, latency=0.0):
        self.data = data or PartnerData()
        self.latency = latency
        self.rate, self.fail_every, self.max_limit = rate, fail_every, max_limit
        self.calls = 0
        self.status_counts = {}
        self._window = []
        self._lock = threading.Lock()
        api = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # keep lab output quiet
                pass

            def _send(self, code, body, headers=None):
                payload = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                with api._lock:
                    api.status_counts[code] = api.status_counts.get(code, 0) + 1

            def do_GET(self):
                with api._lock:
                    api.calls += 1
                    n = api.calls
                    now = time.monotonic()
                    api._window = [t for t in api._window if now - t < 1.0]
                    limited = len(api._window) >= api.rate
                    if not limited:
                        api._window.append(now)
                if self.headers.get("Authorization") != f"Bearer {TOKEN}":
                    return self._send(401, {"error": "invalid or missing token"})
                if limited:
                    return self._send(429, {"error": "rate limit"}, {"Retry-After": "1"})
                if api.fail_every and n % api.fail_every == 0:
                    return self._send(503, {"error": "temporarily unavailable"})
                if api.latency:
                    time.sleep(api.latency)           # pretend the partner is far away
                url = urlparse(self.path)
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                parts = url.path.strip("/").split("/")
                if url.path == "/v1/ratings":
                    return self._ratings(q)
                if len(parts) == 4 and parts[:2] == ["v1", "restaurants"] and parts[3] == "menu":
                    rid = int(parts[2])
                    rng = random.Random(rid)
                    items = [{"sku": f"R{rid}-{k}", "price": round(rng.uniform(60, 600), 2)} for k in range(rng.randint(3, 8))]
                    return self._send(200, {"restaurant_id": rid, "items": items})
                return self._send(404, {"error": "not found"})

            def _ratings(self, q):
                limit = min(int(q.get("limit", 100)), api.max_limit)
                rows = api.data.sorted_rows()
                if "page" in q:                                   # page-number style
                    page = int(q["page"])
                    chunk = rows[(page - 1) * limit: page * limit]
                    return self._send(200, {"data": chunk, "page": page, "total_pages": -(-len(rows) // limit)})
                since = q.get("updated_since", "1970-01-01T00:00:00Z")
                rows = [r for r in rows if r["updated_at"] > since]
                if "cursor" in q:
                    ts, rid = _decode_cursor(q["cursor"])
                    rows = [r for r in rows if (r["updated_at"], r["restaurant_id"]) > (ts, rid)]
                chunk = rows[:limit]
                nxt = _encode_cursor(chunk[-1]) if len(rows) > limit else None
                return self._send(200, {"data": chunk, "next_cursor": nxt})

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


if __name__ == "__main__":
    api = PartnerAPI(port=8765).start()
    print(f"Mock partner API on {api.base_url}  (token: {TOKEN})  Ctrl+C to stop")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        api.stop()

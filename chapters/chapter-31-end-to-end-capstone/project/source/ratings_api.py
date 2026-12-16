"""A local stand-in for a partner REST API: customer ratings of delivered orders.

    python source/ratings_api.py --port 8800          # serve
    GET /v1/ratings?updated_since=2026-12-01T00:00:00&page=1    (Bearer token required)

Behaves like real APIs: needs a token, pages of 100, returns 429 with Retry-After
on the first call to each page 2 (rate limit), and has a few bad records
(stars out of range) for silver to quarantine. Ratings come from Postgres
delivered orders, seeded by order id, and appear 2 hours after delivery.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import psycopg

DSN = os.environ.get("FOODRUN_PG_DSN", "postgresql://foodrun:foodrun@localhost:5433/foodrun")
TOKEN = os.environ.get("RATINGS_API_TOKEN", "local-dev-token")
PAGE = 100
_seen_rate_limit: set[str] = set()


def ratings(since: datetime, until: datetime) -> list[dict]:
    with psycopg.connect(DSN) as con:
        rows = con.execute("""SELECT order_id, restaurant_id, updated_at FROM orders
                              WHERE status = 'delivered' ORDER BY order_id""").fetchall()
    out = []
    for oid, rid, delivered in rows:
        rnd = random.Random(oid)
        if rnd.random() > 0.6:                    # 60% of customers leave a rating
            continue
        rated_at = delivered + timedelta(hours=2)
        if not since <= rated_at < until:
            continue
        stars = rnd.choices([1, 2, 3, 4, 5], weights=[4, 6, 15, 35, 40])[0]
        if oid % 97 == 0:
            stars = 0                             # bad record from the partner
        out.append({"rating_id": f"r-{oid}", "order_id": oid, "restaurant_id": rid, "stars": stars,
                    "comment": rnd.choice(["", "great", "late", "cold food", "loved it"]),
                    "rated_at": rated_at.astimezone(timezone.utc).isoformat()})
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, code: int, body: dict, headers: dict | None = None) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        if url.path == "/health":
            return self._send(200, {"ok": True})
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._send(401, {"error": "unauthorized"})
        if url.path != "/v1/ratings":
            return self._send(404, {"error": "not found"})
        q = parse_qs(url.query)
        since = datetime.fromisoformat(q.get("updated_since", ["1970-01-01T00:00:00+00:00"])[0])
        since = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
        until = datetime.fromisoformat(q["until"][0]) if "until" in q else datetime.now(timezone.utc)
        until = until if until.tzinfo else until.replace(tzinfo=timezone.utc)
        page = int(q.get("page", ["1"])[0])
        key = f"{since.isoformat()}|{page}"
        if page == 2 and key not in _seen_rate_limit:
            _seen_rate_limit.add(key)
            return self._send(429, {"error": "rate limited"}, {"Retry-After": "1"})
        allr = ratings(since, until)
        chunk = allr[(page - 1) * PAGE: page * PAGE]
        nxt = page + 1 if page * PAGE < len(allr) else None
        return self._send(200, {"data": chunk, "page": page, "next_page": nxt, "total": len(allr)})


def serve(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8800)
    a = ap.parse_args()
    print(f"ratings API on http://127.0.0.1:{a.port}/v1/ratings")
    serve(a.port).serve_forever()

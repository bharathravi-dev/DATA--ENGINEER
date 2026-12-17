"""A production-style REST client: auth header, timeouts, retries with backoff, Retry-After, pagination.

Only the standard library is used (urllib), so it also runs inside Spark executors without extra installs.
In real projects `requests` + `tenacity` (or `httpx`) are common; the logic is the same.
"""
import json
import time
import random
import urllib.request
import urllib.error
from urllib.parse import urlencode

RETRYABLE = {429, 500, 502, 503, 504}


class APIError(Exception):
    pass


class Client:
    def __init__(self, base_url, token, timeout=10, max_retries=5, backoff=0.2, sleep=time.sleep):
        self.base_url, self.token, self.timeout = base_url, token, timeout
        self.max_retries, self.backoff, self.sleep = max_retries, backoff, sleep
        self.stats = {"requests": 0, "retries": 0, "waited_s": 0.0}

    def get(self, path, params=None):
        url = f"{self.base_url}{path}" + (f"?{urlencode(params)}" if params else "")
        for attempt in range(self.max_retries + 1):
            self.stats["requests"] += 1
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as e:
                if e.code not in RETRYABLE or attempt == self.max_retries:
                    raise APIError(f"{e.code} for {url}: {e.read()[:200]!r}") from None
                retry_after = e.headers.get("Retry-After")
                wait = float(retry_after) if retry_after else self.backoff * (2 ** attempt) + random.uniform(0, self.backoff)
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == self.max_retries:
                    raise APIError(f"network error for {url}: {e}") from None
                wait = self.backoff * (2 ** attempt)
            self.stats["retries"] += 1
            self.stats["waited_s"] += wait
            self.sleep(wait)

    def iter_ratings(self, updated_since=None, limit=200):
        """Follow next_cursor until the API says there are no more pages. Yields one page (list) at a time."""
        params = {"limit": limit}
        if updated_since:
            params["updated_since"] = updated_since
        while True:
            body = self.get("/v1/ratings", params)
            yield body["data"]
            if not body.get("next_cursor"):
                return
            params["cursor"] = body["next_cursor"]

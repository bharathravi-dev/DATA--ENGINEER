"""Scenario: the nightly extract from a partner's REST API fails halfway with HTTP 429 and restarts from
page 1 every night. Fix: pacing, retry-after, and a cursor checkpoint so a rerun resumes."""
import json
import os
import tempfile


class PartnerAPI:
    """Mock API: 120 pages, allows 5 requests per (simulated) second, then answers 429 with retry-after."""
    def __init__(self):
        self.clock, self.window, self.calls, self.hits = 0.0, [], 0, 0

    def get(self, page):
        self.calls += 1
        self.window = [t for t in self.window if t > self.clock - 1.0]
        if len(self.window) >= 5:
            self.hits += 1
            return 429, {"retry_after": 1.0}
        self.window.append(self.clock)
        return 200, {"page": page, "rows": [f"p{page}-{i}" for i in range(50)], "next": page + 1 if page < 120 else None}


def naive(api):
    page, rows, fails = 1, [], 0
    while page:
        code, body = api.get(page)
        api.clock += 0.01
        if code == 429:
            fails += 1
            if fails > 3:
                return rows, "gave up after repeated 429s"
            continue
        rows += body["rows"]
        page = body["next"]
    return rows, "ok"


def paced(api, ckpt, crash_at=None):
    state = json.load(open(ckpt)) if os.path.exists(ckpt) else {"page": 1, "rows": 0}
    page, n = state["page"], state["rows"]
    while page:
        if crash_at and page == crash_at:
            return n, f"crashed at page {page}"
        code, body = api.get(page)
        if code == 429:
            api.clock += body["retry_after"]                 # honour retry-after
            continue
        api.clock += 0.2                                     # pace: 5 requests per second
        n += len(body["rows"])                               # (write rows to staging here)
        page = body["next"]
        json.dump({"page": page, "rows": n}, open(ckpt, "w"))   # checkpoint after each committed page
    return n, "ok"


rows, status = naive(PartnerAPI())
print(f"naive loop:            {len(rows):5d} rows, status: {status}")
ckpt = os.path.join(tempfile.mkdtemp(), "cursor.json")
api = PartnerAPI()
n, status = paced(api, ckpt, crash_at=70)
print(f"paced, run 1:          {n:5d} rows, status: {status}")
n, status = paced(api, ckpt)
print(f"paced, rerun resumes:  {n:5d} rows, status: {status}; total calls {api.calls}, 429s {api.hits}, "
      f"simulated time {api.clock:.0f}s")
print("Also: incremental extracts (updated_since cursor) instead of full pulls; ask the partner for a bulk export.")

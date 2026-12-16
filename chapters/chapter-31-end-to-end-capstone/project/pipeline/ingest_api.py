"""Bronze ratings: pull new ratings from the partner REST API (paged, rate-limited) into Delta.

Incremental by watermark: ask for records updated since the last high-water mark
minus a 1-hour overlap (late records), up to the run's 'now'. The overlap creates
duplicates on purpose; silver dedupes by rating_id. The watermark only moves after
the data is safely written, so a crash means a re-fetch, never a gap.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import requests

from pipeline.common import BRONZE, CFG, LAKE, env

STATE = LAKE / "_state" / "ratings_watermark.json"
OVERLAP = timedelta(hours=1)


def fetch_all(base_url: str, token: str, since: datetime, until: datetime, max_retries: int = 5) -> tuple[list, int]:
    out, page, retries = [], 1, 0
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {token}"
    while page:
        for attempt in range(max_retries + 1):
            r = s.get(f"{base_url}/v1/ratings", timeout=10,
                      params={"updated_since": since.isoformat(), "until": until.isoformat(), "page": page})
            if r.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                retries += 1
                time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))
                continue
            r.raise_for_status()
            break
        body = r.json()
        out.extend(body["data"])
        page = body["next_page"]
    return out, retries


def run(spark, now: datetime) -> dict:
    base = env("ratings_api.url_env", "http://127.0.0.1:8800")
    token = os.environ.get(CFG["ratings_api"]["token_env"], "local-dev-token")
    wm = datetime.fromisoformat(json.loads(STATE.read_text())["high_water"]) if STATE.exists() \
        else datetime(2026, 1, 1, tzinfo=timezone.utc)
    since = wm - OVERLAP
    records, retries = fetch_all(base, token, since, now, CFG["ratings_api"]["max_retries"])
    if records:
        batch = str(uuid.uuid4())
        rows = [dict(r, ingested_at=datetime.now(timezone.utc).isoformat(), batch_id=batch) for r in records]
        df = spark.createDataFrame(rows, "rating_id string, order_id long, restaurant_id int, stars int, "
                                         "comment string, rated_at string, ingested_at string, batch_id string")
        df.write.format("delta").mode("append").save(str(BRONZE / "ratings_raw"))
        wm = max(wm, max(datetime.fromisoformat(r["rated_at"]) for r in records))
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"high_water": wm.isoformat()}))
    return {"fetched": len(records), "retries": retries, "high_water": wm.isoformat(), "asked_since": since.isoformat()}

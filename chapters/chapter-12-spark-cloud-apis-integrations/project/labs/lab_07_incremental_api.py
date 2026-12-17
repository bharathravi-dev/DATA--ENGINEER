"""Lab 07: incremental API loads with a watermark, an overlap window and an idempotent MERGE.

Three ways to load the partner's ratings each day, compared on the same simulated days:
  A. full refresh        - pull everything every day
  B. watermark only      - updated_since = last max(updated_at)
  C. watermark + overlap - updated_since = watermark - 10 minutes, MERGE removes the duplicates
Before day 4, a "late" update arrives stamped 2 minutes BEHIND the watermark: B misses it, C catches it.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api.mock_partner_api import PartnerAPI, PartnerData, TOKEN  # noqa: E402
from api.client import Client  # noqa: E402
from common import get_spark, WORK  # noqa: E402
from pipeline.foodrun_integrations import ingest_ratings  # noqa: E402

spark = get_spark("ch12-lab07")
base = WORK / "lab07"
shutil.rmtree(base, ignore_errors=True)


def scenario(name, overlap_s, full_refresh=False):
    api = PartnerAPI(data=PartnerData(seed=11), rate=1000).start()
    lake, state, log = base / name, {}, []
    for day in [1, 2, 3, 4]:
        if day == 2:
            api.data.advance_day(changed=300, new=50)
        if day == 3:
            api.data.advance_day(changed=100, new=0)
        if day == 4:
            # right after day 3's load, an update lands on the partner's side stamped 2 minutes BEFORE the
            # newest row we already loaded (clock skew / a slow replica / a delayed batch on their side)
            api.data.late_update(rid=7, seconds_back=120)
            api.data.advance_day(changed=100, new=0)
        if full_refresh:
            state = {}
        c = Client(api.base_url, TOKEN)
        r = ingest_ratings(spark, c, lake, state, overlap_s=overlap_s)
        log.append(f"day {day}: fetched {r['fetched']:4d} ({r['api_requests']:2d} req) ins {r['inserted']:4d} upd {r['updated']:3d}")
    silver = spark.read.format("delta").load(str(lake / "silver" / "ratings"))
    r7 = silver.filter("restaurant_id = 7").first()
    truth = api.data.rows[7]
    api.stop()
    return log, silver.count(), r7.rating, truth["rating"]


for name, ov, full in [("A_full_refresh", 0, True), ("B_watermark_only", 0, False), ("C_watermark_overlap_10min", 600, False)]:
    log, n, got, truth = scenario(name, ov, full)
    print(f"== {name} ==")
    for l in log:
        print("    " + l)
    print(f"    silver rows {n} | restaurant 7 rating in lake {got} vs partner {truth} -> {'OK' if got == truth else 'MISSED the late update'}")

print("\n== Re-running the same day is harmless (MERGE only updates when the incoming row is newer) ==")
api = PartnerAPI(data=PartnerData(seed=11), rate=1000).start()
lake, state = base / "rerun", {}
ingest_ratings(spark, Client(api.base_url, TOKEN), lake, state)
st_copy = dict(state)
for i in range(2):
    s = dict(st_copy)                     # pretend the state save failed: same watermark again
    r = ingest_ratings(spark, Client(api.base_url, TOKEN), lake, s, overlap_s=600)
    print(f"    re-run {i+1}: fetched {r['fetched']} -> inserted {r['inserted']}, updated {r['updated']}")
print(f"    silver rows still {spark.read.format('delta').load(str(lake / 'silver' / 'ratings')).count()}")
api.stop()
spark.stop()

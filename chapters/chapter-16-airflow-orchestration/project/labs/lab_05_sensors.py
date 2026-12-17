"""Lab 05: poke vs reschedule vs deferrable sensors waiting for a landing file that arrives 20 s later."""
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import lib, reset_dag, show_notes, show_tis, task_instances, trigger, wait_run  # noqa: E402

D = "l05_sensors"
DAY = "2026-03-03"
shutil.rmtree(lib.LANDING / DAY, ignore_errors=True)
reset_dag(D)
run = trigger(D, logical_date=f"{DAY}T00:00:00Z")
time.sleep(18)
print("== 18 s in, no file yet: sensor states ==")
for t in task_instances(D, run):
    print(f"    {t['task_id']:18s} {t['state']}")
print("\n== the upstream export lands (landing/2026-03-03/_SUCCESS) ==")
lib.make_landing(DAY)
r = wait_run(D, run)
print(f"== run {r['state']} ==")
show_tis(D, run)
show_notes(D)

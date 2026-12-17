"""Lab 08: retries with backoff, alert callbacks, execution_timeout."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import lib, reset_dag, show_notes, show_tis, trigger, wait_run  # noqa: E402

D = "l08_retries_alerting"
(lib.HOME / "l08_attempts.txt").unlink(missing_ok=True)
reset_dag(D)
run = trigger(D, logical_date="2026-03-02T00:00:00Z")
r = wait_run(D, run)
print(f"== run {r['state']} ==")
show_tis(D, run)
print("\n== callbacks (stand-ins for Slack / PagerDuty) ==")
show_notes(D)

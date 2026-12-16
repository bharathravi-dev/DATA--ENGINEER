"""Lab 07: what a Snowflake warehouse costs, simulated second by second.

Billing rules modelled (standard warehouses):
- credits/hour double with each size: XS 1, S 2, M 4, L 8, XL 16, 2XL 32 ...
- billed per second while running, with a 60-second minimum each time it resumes
- it keeps running (and billing) until AUTO_SUSPEND seconds of idle
- a bigger size runs a scan-heavy query faster (here: half the time per size step,
  down to a floor), so bigger is often *not* more expensive for big queries
Price per credit depends on edition, cloud and region (roughly $2-4 on demand);
we use $3. Check your contract or the pricing page before quoting numbers.
"""
from __future__ import annotations

import random

CREDITS = {"XS": 1, "S": 2, "M": 4, "L": 8, "XL": 16, "2XL": 32}
PRICE = 3.0


def simulate(arrivals: list[int], work_xs_s: float, size: str, auto_suspend: int) -> dict:
    """arrivals: second of day for each query; work_xs_s: query runtime on XS (seconds)."""
    step = list(CREDITS).index(size)
    runtime = max(work_xs_s / (2 ** step), 2.0)          # parallelism helps until a floor
    billed, sessions, cur_s, cur_e, busy = 0.0, 0, None, None, 0.0     # one "session" = resume ... suspend
    for t in sorted(arrivals):
        start = max(t, busy)
        end = start + runtime
        busy = end
        if cur_e is None or start > cur_e:
            if cur_s is not None:
                billed += max(cur_e - cur_s, 60)
            cur_s, sessions = start, sessions + 1
        cur_e = end + auto_suspend
    billed += max(cur_e - cur_s, 60)
    credits = billed / 3600 * CREDITS[size]
    return {"size": size, "auto_suspend_s": auto_suspend, "query_s": round(runtime, 1), "resumes": sessions,
            "billed_min": round(billed / 60, 1), "credits": round(credits, 2), "usd_day": round(credits * PRICE, 2)}


def main() -> list[dict]:
    rnd = random.Random(7)
    # 300 dashboard queries between 09:00 and 19:00, in bursts around 09:30 and 14:00
    arr = [int(rnd.gauss(9.5 * 3600, 1200)) for _ in range(150)] + [int(rnd.gauss(14 * 3600, 1800)) for _ in range(150)]
    rows = []
    print("300 dashboard queries a day, each 40 s on XS\n")
    print(f"{'size':5}{'suspend':>9}{'query s':>9}{'resumes':>9}{'billed min':>12}{'credits':>9}{'USD/day':>9}")
    for size, sus in [("XS", 600), ("XS", 60), ("S", 60), ("M", 60), ("L", 60), ("XL", 60)]:
        r = simulate(arr, 40, size, sus)
        rows.append(r)
        print(f"{r['size']:5}{r['auto_suspend_s']:>9}{r['query_s']:>9}{r['resumes']:>9}{r['billed_min']:>12}"
              f"{r['credits']:>9}{r['usd_day']:>9}")
    print("\nOne nightly 2-hour XS job (7,200 s on XS):")
    for size in ["XS", "M", "XL"]:
        r = simulate([0], 7200, size, 60)
        rows.append(r)
        print(f"  {size:3} runs {r['query_s'] / 60:6.1f} min, {r['credits']:5.2f} credits, ${r['usd_day']}")
    return rows


if __name__ == "__main__":
    main()

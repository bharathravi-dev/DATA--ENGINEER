"""Scenario: the job succeeded but wrote 0 rows (or 40% fewer). Volume anomaly checks catch what exit codes don't."""
import statistics

history = [412_300, 398_750, 405_100, 421_900, 417_200, 399_800, 409_600]   # last 7 days, same weekday pattern
today_cases = {"normal": 404_900, "source export was empty": 0, "one region's file missing": 246_000,
               "duplicate file loaded twice": 812_400}
med = statistics.median(history)
mad = statistics.median(abs(x - med) for x in history)
print(f"7-day median {med:,.0f}, MAD {mad:,.0f}")
for name, n in today_cases.items():
    z = (n - med) / (1.4826 * mad)
    verdict = "PASS" if abs(z) < 5 and 0.7 * med < n < 1.3 * med else "FAIL -> block downstream, page owner"
    print(f"{name:28s} rows {n:>9,}  robust z {z:8.1f}  {verdict}")
print("\nRules: check row counts against history (by weekday at scale), never accept 0 rows silently,"
      " and let the check fail the task so downstream jobs wait.")

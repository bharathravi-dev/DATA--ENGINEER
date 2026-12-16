"""Scenario: revenue fell 30% overnight but the job is green. Upstream renamed `amount` to `order_amount`;
the load kept running and filled `amount` with NULL. Catch it with a contract and a null-rate check."""
import duckdb
import numpy as np
import pandas as pd

rng = np.random.default_rng(23)


def batch(day, renamed):
    n = 10_000
    df = pd.DataFrame({"order_id": range(day * n, (day + 1) * n), "city": rng.choice(["BLR", "PNQ", "DEL"], n),
                       "amount": rng.uniform(150, 1200, n).round(2)})
    if renamed:                                                       # 30% of producers deployed the rename
        df.loc[df.index < 3000, "order_amount"] = df.loc[df.index < 3000, "amount"]
        df.loc[df.index < 3000, "amount"] = np.nan
    return df


CONTRACT = {"required": ["order_id", "city", "amount"], "max_null_rate": {"amount": 0.001}}
con = duckdb.connect()
for day, renamed in [(1, False), (2, False), (3, True)]:
    df = batch(day, renamed)
    cur = con.cursor()
    cur.register("b", df)
    revenue, nulls = cur.execute("SELECT round(sum(amount)), avg((amount IS NULL)::INT) FROM b").fetchone()
    unknown = sorted(set(df.columns) - set(CONTRACT["required"]))
    issues = []
    if nulls > CONTRACT["max_null_rate"]["amount"]:
        issues.append(f"amount null rate {nulls:.1%}")
    if unknown:
        issues.append(f"unexpected columns {unknown}")
    print(f"day {day}: revenue {revenue:>12,.0f}  checks: {'PASS' if not issues else 'FAIL -> quarantine batch: ' + '; '.join(issues)}")
print("\nFix: quarantine the batch, map order_amount -> amount (coalesce), reload day 3, tell the producer.")
print("Prevent: data contracts in CI for producers, schema registry compatibility rules, null-rate and"
      " volume checks that fail the load instead of logging a warning.")

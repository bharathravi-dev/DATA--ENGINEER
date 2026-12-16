"""More designs 04: ML feature platform. Point-in-time correct training data vs feature leakage.
Feature: restaurant's average prep time over the previous 7 days. Label: was the order late?"""
import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

rng = np.random.default_rng(22)
n = 40_000
rest = rng.integers(1, 201, n)
day = rng.integers(0, 60, n)
base = rng.normal(18, 4, 201)                                    # each restaurant's normal prep time
drift = np.where(day >= 30, rng.normal(0, 6, 201)[rest], 0)      # some kitchens change after day 30
prep = np.clip(base[rest] + drift + rng.normal(0, 6, n), 5, None)
late = (prep + rng.normal(0, 6, n) > 26).astype(int)
orders = pd.DataFrame({"order_id": np.arange(n), "restaurant_id": rest,
                       "ts": pd.Timestamp("2026-10-01") + pd.to_timedelta(day * 86400 + rng.integers(0, 86400, n), unit="s"),
                       "prep_min": prep.round(1), "late": late})
con = duckdb.connect()
con.register("orders", orders)

# daily feature table, as a feature pipeline would publish it (value known at the END of each day)
con.execute("""CREATE TABLE f_daily AS
  SELECT restaurant_id, CAST(ts AS DATE) + 1 AS available_from, avg(prep_min) avg_prep_day, count(*) n
  FROM orders GROUP BY ALL""")
con.execute("""CREATE TABLE f_7d AS
  SELECT restaurant_id, available_from,
         sum(avg_prep_day * n) OVER w / sum(n) OVER w AS avg_prep_7d
  FROM f_daily WINDOW w AS (PARTITION BY restaurant_id ORDER BY available_from
                            RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW)""")

# leaky: join the daily table on the order's own date. That row is only published at the end of the day
# and its average includes this order's own prep time: information the model can't have at order time.
leaky = con.execute("""SELECT o.order_id, o.late, f.avg_prep_day f, o.ts FROM orders o
                       JOIN f_daily f ON f.restaurant_id = o.restaurant_id AND f.available_from = CAST(o.ts AS DATE) + 1""").df()
# point-in-time: latest feature value available before the order (ASOF join)
pit = con.execute("""SELECT o.order_id, o.late, f.avg_prep_7d f, o.ts FROM orders o
                     ASOF LEFT JOIN f_7d f ON o.restaurant_id = f.restaurant_id AND o.ts >= f.available_from""").df()
pit["f"] = pit["f"].fillna(pit["f"].mean())


def auc(frame):
    frame = frame.sort_values("ts")
    train, test = frame[frame.ts < "2026-11-15"], frame[frame.ts >= "2026-11-15"]
    m = LogisticRegression().fit(train[["f"]], train.late)
    return roc_auc_score(train.late, m.predict_proba(train[["f"]])[:, 1]), roc_auc_score(test.late, m.predict_proba(test[["f"]])[:, 1])


# what production really sees for the test period: the point-in-time feature
prod = pit[pit.ts >= "2026-11-15"]
for name, frame in [("leaky (same-day average)", leaky), ("point-in-time (ASOF, 7 days)", pit)]:
    tr, te = auc(frame)
    m = LogisticRegression().fit(frame[frame.ts < "2026-11-15"][["f"]], frame[frame.ts < "2026-11-15"].late)
    live = roc_auc_score(prod.late, m.predict_proba(prod[["f"]])[:, 1])
    print(f"{name:30s} train AUC {tr:.3f}  offline test AUC {te:.3f}  AUC on live features {live:.3f}")
print("\nThe leaky model promised a higher test AUC than it delivers on live features; the point-in-time model\n"
      "reports the number production actually gets. (One feature, so live AUC is equal; with many features,\n"
      "leaky training also learns the wrong weights.)")
print(f"Rows: {n:,} orders; feature rows: {con.execute('SELECT count(*) FROM f_7d').fetchone()[0]:,}")

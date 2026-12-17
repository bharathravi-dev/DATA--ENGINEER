"""Lab 07: feature engineering for ML without leakage (point-in-time joins, the core idea of a feature store),
then MLOps basics with MLflow: track runs, register a model, promote it with an alias, load it, check drift."""
import logging
import os
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")
logging.getLogger("mlflow").setLevel(logging.ERROR)
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")   # no usage pings
os.environ.setdefault("DO_NOT_TRACK", "true")
import duckdb  # noqa: E402
import mlflow  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from common import WORK, title  # noqa: E402

title("1. data: 60 days of orders; label = delivered more than 40 minutes after ordering")
rng = np.random.default_rng(7)
n, R = 6_000, 40
day = rng.integers(0, 60, n)
rest = rng.integers(0, R, n)
base_prep = rng.uniform(8, 22, R)
trend = rng.normal(0, 0.12, R)                                      # some kitchens get slower over time
prep = base_prep[rest] + trend[rest] * day + rng.normal(0, 9, n)
dist = rng.gamma(2.0, 1.6, n)
hour = rng.choice([12, 13, 19, 20, 21, 15, 22], n)
minutes = prep + 2.5 * dist + 6 * np.isin(hour, [19, 20, 21]) + rng.normal(0, 5, n)
late = (minutes > 40).astype(int)
con = duckdb.connect()
import pandas as pd  # noqa: E402

orders = pd.DataFrame({"order_id": np.arange(n), "day": day, "restaurant_id": rest, "distance_km": dist.round(2),
                       "hour": hour, "minutes": minutes.round(1), "late": late}).sort_values("day")
con.register("orders", orders)
print(f"  {n} orders, {R} restaurants, late rate {late.mean():.1%}; train = days 0-44, test = days 45-59")

title("2. features: leaky vs point-in-time")
feats = con.sql("""
WITH daily AS (SELECT restaurant_id, day, avg(minutes) AS m, count(*) AS c FROM orders GROUP BY ALL)
SELECT o.*,
       -- LEAKY: the restaurant's average delivery time on the order's own day, including this order and later ones
       avg(o.minutes) OVER (PARTITION BY o.restaurant_id, o.day)                            AS rest_avg_leaky,
       -- POINT-IN-TIME: only days strictly before the order's day, last 7 days (what a feature store serves)
       (SELECT sum(d.m * d.c) / sum(d.c) FROM daily d
        WHERE d.restaurant_id = o.restaurant_id AND d.day BETWEEN o.day - 7 AND o.day - 1)   AS rest_avg_7d
FROM orders o""").df()
feats["rest_avg_7d"] = feats.rest_avg_7d.fillna(feats.rest_avg_7d.mean())
feats["evening"] = feats.hour.isin([19, 20, 21]).astype(int)
train, test = feats[feats.day < 45], feats[feats.day >= 45]
print(feats[["day", "restaurant_id", "rest_avg_leaky", "rest_avg_7d", "late"]].head(3).round(2).to_string(index=False))

import shutil  # noqa: E402

(WORK / "mlflow.db").unlink(missing_ok=True)          # start fresh so the lab output is reproducible
shutil.rmtree(WORK / "mlruns", ignore_errors=True)
mlflow.set_tracking_uri(f"sqlite:///{WORK / 'mlflow.db'}")
if mlflow.get_experiment_by_name("foodrun-late-delivery") is None:
    mlflow.create_experiment("foodrun-late-delivery", artifact_location=(WORK / "mlruns").as_uri())
mlflow.set_experiment("foodrun-late-delivery")
results = {}
for name, cols in {"leaky": ["distance_km", "evening", "rest_avg_leaky"], "point_in_time": ["distance_km", "evening", "rest_avg_7d"]}.items():
    with mlflow.start_run(run_name=name) as run:
        model = LogisticRegression(max_iter=500).fit(train[cols], train.late)
        auc_test = roc_auc_score(test.late, model.predict_proba(test[cols])[:, 1])
        # in production the leaky feature isn't available: the service can only compute the trailing value
        prod = test[cols].copy()
        if "rest_avg_leaky" in cols:
            prod["rest_avg_leaky"] = test.rest_avg_7d
        auc_prod = roc_auc_score(test.late, model.predict_proba(prod)[:, 1])
        mlflow.log_params({"features": ",".join(cols), "model": "LogisticRegression", "train_days": "0-44"})
        mlflow.log_metrics({"auc_offline_test": auc_test, "auc_production": auc_prod})
        info = mlflow.sklearn.log_model(model, name="model", input_example=train[cols].head(3))
        results[name] = (auc_test, auc_prod, run.info.run_id, info.model_uri, cols)
        print(f"  {name:14s} offline test AUC {auc_test:.3f}   with features as served in production {auc_prod:.3f}")
lk, pt = results["leaky"], results["point_in_time"]
print(f"  The leaky model promised {lk[0]:.3f} offline and delivers {lk[1]:.3f} once it only gets the features production")
print(f"  can compute: the offline number was false. The point-in-time model's estimate ({pt[0]:.3f}) is honest.")
print("  Feature stores (Databricks Feature Engineering in UC, SageMaker / Vertex AI Feature Store, Feast) prevent")
print("  this with timestamped feature tables and point-in-time lookups for training, and the same definitions online.")

title("3. MLflow: compare runs, register the point-in-time model, promote it with an alias")
runs = mlflow.search_runs(order_by=["start_time ASC"])
print(runs[["tags.mlflow.runName", "metrics.auc_offline_test", "metrics.auc_production"]].round(3).to_string(index=False))
auc_t, auc_p, run_id, uri, cols = results["point_in_time"]
mv = mlflow.register_model(uri, "foodrun_late_delivery")
client = mlflow.MlflowClient()
client.set_registered_model_alias("foodrun_late_delivery", "champion", mv.version)
print(f"  registered foodrun_late_delivery version {mv.version}, alias 'champion' -> v{mv.version}")
loaded = mlflow.sklearn.load_model("models:/foodrun_late_delivery@champion")
p_late = loaded.predict_proba(test[cols].head(3))[:, 1]
print(f"  loaded models:/foodrun_late_delivery@champion; P(late) for 3 test orders: {np.round(p_late, 3).tolist()}")
print("  Serving code always loads by alias, so promoting a new version (or rolling back) is a metadata change.")

title("4. drift: is this week's data like the training data?")


def psi(expected, actual, bins=10):
    edges = np.quantile(expected, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))


this_week_same = rng.gamma(2.0, 1.6, 2000)
this_week_new_zone = rng.gamma(2.0, 2.3, 2000)                       # a new suburb: longer trips
print(f"  distance_km PSI, normal week: {psi(train.distance_km, this_week_same):.3f}")
print(f"  distance_km PSI, after launching a far suburb: {psi(train.distance_km, this_week_new_zone):.3f}")
print("  Rule of thumb: < 0.1 stable, 0.1-0.25 watch, > 0.25 investigate / retrain. Same monitors as Ch 20, on features.")

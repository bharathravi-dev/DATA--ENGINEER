# 08: Feature Stores and MLOps Awareness (MLflow) ➕

> Data engineers feed machine learning: features, training sets, scoring pipelines. The most expensive ML bug is a data bug: a feature computed with information the model won't have in production. This lesson shows that leak, how feature stores prevent it, and the MLflow basics every data engineer should recognise.

## What you'll learn
- Features, labels, training/serving skew and point-in-time correctness
- What a feature store does (offline + online, point-in-time joins)
- MLflow: tracking, model registry, aliases, loading a model
- Drift monitoring with PSI
- Who owns what between DE, DS and ML engineering

**Lab:** [project/labs/lab_07_features_mlflow.py](project/labs/lab_07_features_mlflow.py) · output [results/labs/lab_07_features_mlflow.txt](project/results/labs/lab_07_features_mlflow.txt)

---

## 1. The problem: features from the future
The lab predicts whether a FoodRun order will be late (> 40 minutes), from distance, time of day, and the restaurant's recent average delivery time. Two ways to compute that last feature:
- **leaky**: the restaurant's average over the *same day*, including orders after this one (easy with a GROUP BY, and wrong);
- **point-in-time**: the average over the previous 7 days, using only orders before this one (what the production service can actually compute).
```
leaky          offline test AUC 0.888   with features as served in production 0.827
point_in_time  offline test AUC 0.825   with features as served in production 0.825
```
The leaky model *looks* better offline and is worse in production. Nobody notices until the business does. This is **training/serving skew**, and **point-in-time correctness** is the cure: every training row may only use feature values known at its timestamp (an as-of join, like the SCD2 joins in Ch 4).

## 2. Feature stores
A feature store manages feature definitions and their values:
| Part | Job |
|---|---|
| Feature tables | timestamped feature values keyed by entity (`restaurant_id`, `ts`) in the lakehouse |
| Offline store | history for training; **point-in-time joins** to labels |
| Online store | low-latency lookups at serving time (Redis, DynamoDB, Cosmos DB, Lakebase/online tables) |
| Same definitions both ways | removes skew: one computation feeds training and serving |
| Lineage and discovery | which models use which features; reuse across teams |
Products: Databricks Feature Engineering in Unity Catalog, SageMaker Feature Store, Vertex AI Feature Store, Feast (open source), Tecton.
```python
# ⚠️ NOT RUN: Databricks Feature Engineering, point-in-time training set
from databricks.feature_engineering import FeatureEngineeringClient, FeatureLookup
fe = FeatureEngineeringClient()
training = fe.create_training_set(df=labels,               # order_id, restaurant_id, ordered_at, late
    feature_lookups=[FeatureLookup(table_name="ml.restaurant_features", lookup_key="restaurant_id",
                                   timestamp_lookup_key="ordered_at")],   # as-of join: no future values
    label="late")
```
For data engineers, most feature work is ordinary pipeline work: incremental aggregates (Ch 14 windows), SCD-style history, freshness SLOs (Ch 20), backfills.

## 3. MLflow
MLflow is the common open-source MLOps tool (managed in Databricks, SageMaker and Azure ML). The lab uses a local SQLite tracking store:
| Concept | What | Lab |
|---|---|---|
| **Experiment / run** | each training run logs params, metrics, artifacts | `leaky` and `point_in_time` runs with AUCs |
| **Model logging** | the model plus its environment and signature | `mlflow.sklearn.log_model` |
| **Registry** | named, versioned models (in Unity Catalog on Databricks) | `foodrun_late_delivery` v1 |
| **Aliases** | movable pointers like `champion`, `challenger` | serving loads `models:/foodrun_late_delivery@champion` |
| **Tracing / GenAI eval** | traces of LLM/RAG calls, evaluation of answers | relevant to lessons 02–05 ⚠️ NOT RUN here |
Promotion and rollback become a metadata change (move the alias), which is the same blue/green idea as the index swap in the mini project and the deployment patterns in Ch 19.

## 4. Drift
Models degrade when the data changes. The **population stability index** compares a feature's distribution now vs at training:
```
distance_km PSI, normal week: 0.005
distance_km PSI, after launching a far suburb: 0.224
```
Rule of thumb: < 0.1 stable, 0.1–0.25 watch, > 0.25 investigate or retrain. Monitor input features (PSI, null rates, ranges), predictions (distribution), and outcomes when labels arrive (actual late rate vs predicted). These are the same monitors as Ch 20, pointed at features.

## 5. Who owns what
| Data engineering | Data science | ML engineering / platform |
|---|---|---|
| source data, feature pipelines, point-in-time training sets, freshness and quality | features ideas, models, evaluation | serving, registry, CI/CD for models, monitoring infrastructure |
In smaller teams one person does all three. In interviews, show you know the hand-offs and the failure modes (leakage, skew, stale features, silent drift).

## Check yourself
1. Explain the leaky feature in one sentence and how a point-in-time join prevents it.
2. Why does a feature store need both an offline and an online store?
3. What does an MLflow alias give you that a version number doesn't?
4. A PSI of 0.3 on `distance_km`: what do you do?

---

**Next:** [09: Mini Project: FoodRun Support Assistant Knowledge Pipeline](09-mini-project-support-assistant-pipeline.md)

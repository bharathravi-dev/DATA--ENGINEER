#!/usr/bin/env bash
# Submit a PySpark job to Serverless for Apache Spark (no cluster to manage). NOT RUN here.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}" "${REGION:=asia-south1}"
cat > /tmp/daily_city.py <<'PY'
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.appName("foodrun-daily-city").getOrCreate()
df = spark.read.json("gs://%s-raw/orders/dt=*/part-*.jsonl")
out = (df.where("status = 'delivered'")
         .withColumn("item", F.explode("items"))
         .groupBy(F.to_date(F.from_utc_timestamp("placed_at", "Asia/Kolkata")).alias("order_date"), "city")
         .agg(F.round(F.sum(F.col("item.qty") * F.col("item.price")), 2).alias("revenue")))
out.write.format("bigquery").option("writeMethod", "direct").mode("overwrite").save("mart.daily_city_spark")
PY
sed -i "s/%s/${PROJECT_ID}/" /tmp/daily_city.py
gcloud dataproc batches submit pyspark /tmp/daily_city.py --region="$REGION" \
  --service-account="sa-transform@${PROJECT_ID}.iam.gserviceaccount.com" --version=2.3

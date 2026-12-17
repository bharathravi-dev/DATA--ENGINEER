# Databricks notebook source
# Ingest the day's landing files into the bronze table with Auto Loader (Chapter 7 / 14 patterns).
# ⚠️ NOT RUN: needs a Databricks workspace.
catalog = dbutils.widgets.get("catalog")  # noqa: F821  (dbutils/spark exist inside Databricks)
(spark.readStream.format("cloudFiles")  # noqa: F821
    .option("cloudFiles.format", "csv")
    .option("cloudFiles.schemaLocation", f"/Volumes/{catalog}/landing/_schemas/orders")
    .load(f"/Volumes/{catalog}/landing/orders/")
    .writeStream.option("checkpointLocation", f"/Volumes/{catalog}/landing/_checkpoints/orders")
    .trigger(availableNow=True)
    .toTable(f"{catalog}.bronze.orders"))

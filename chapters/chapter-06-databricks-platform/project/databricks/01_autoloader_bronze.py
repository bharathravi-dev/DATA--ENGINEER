# Databricks notebook source
# MAGIC %md
# MAGIC # FoodRun bronze with Auto Loader (lesson 08)
# MAGIC
# MAGIC ⚠️ NOT RUN YET. Written from the Databricks docs (checked 2026-12-13), not run on a workspace.
# MAGIC The local version of the same idea, `local/01_bronze_ingest.py`, WAS run (see `results/run_output.txt`).
# MAGIC
# MAGIC Run `00_unity_catalog_setup.sql` first and upload batch 1 into the landing volume.
# MAGIC Run this notebook, upload batches 2 and 3, and run it again: only the new files are read.

# COMMAND ----------

dbutils.widgets.text("catalog", "foodrun_dev")
catalog = dbutils.widgets.get("catalog")

landing = f"/Volumes/{catalog}/raw/landing/orders/"
checkpoint = f"/Volumes/{catalog}/raw/checkpoints/bronze_orders/"
target = f"{catalog}.bronze.orders"
print(landing, checkpoint, target)

# COMMAND ----------

from pyspark.sql import functions as F

orders = (
    spark.readStream.format("cloudFiles")                   # cloudFiles = Auto Loader
    .option("cloudFiles.format", "json")                    # the files are JSON lines
    .option("cloudFiles.schemaLocation", checkpoint)        # where the inferred schema is saved
    .option("cloudFiles.inferColumnTypes", "true")          # infer INT/BIGINT, not all strings
    .option("cloudFiles.schemaEvolutionMode", "rescue")     # new fields -> _rescued_data, never fail
    .load(landing)
    .select(
        "*",
        F.col("_metadata.file_name").alias("_source_file"),
        F.current_timestamp().alias("_ingested_at"),
    )
)

# COMMAND ----------

query = (
    orders.writeStream
    .option("checkpointLocation", checkpoint)               # remembers which files are done
    .trigger(availableNow=True)                             # read everything new, then stop
    .toTable(target)                                        # a managed Delta table in Unity Catalog
)
query.awaitTermination()

# COMMAND ----------

display(spark.sql(f"""
  SELECT _source_file, count(*) AS rows, count(_rescued_data) AS rescued
  FROM {target}
  GROUP BY _source_file
  ORDER BY _source_file
"""))
# Expected after all 3 batches (same data as the local run):
# six files with 506 / 507 rows each, 3,039 rows in total; the two 2026-03-03 files
# have every row rescued, because tip_amount was not in the schema inferred from batch 1.

# Fabric Lakehouse notebook (PySpark). NOT RUN here. Attach it to a Lakehouse named foodrun_lh.
# In Fabric, `spark` exists already; Files/ and Tables/ are the Lakehouse's OneLake folders.
from delta.tables import DeltaTable
from pyspark.sql import functions as F

# Parameters cell (a pipeline can pass run_date)
run_date = "2026-12-01"

# Bronze: raw JSON from Files (landed by a pipeline Copy activity or a shortcut to ADLS)
raw = (spark.read.json(f"Files/raw/orders/date={run_date}/")
            .withColumn("_ingested_at", F.current_timestamp())
            .withColumn("_source_file", F.col("_metadata.file_path")))
raw.write.format("delta").mode("append").saveAsTable("bronze_orders")

# Silver: typed, deduplicated, MERGE (rerun-safe)
src = (spark.table("bronze_orders").where(F.col("_source_file").contains(f"date={run_date}"))
         .select("order_id", "customer_id", "city", "status", F.col("amount").cast("decimal(12,2)").alias("amount"),
                 F.to_timestamp("placed_at").alias("placed_at"))
         .withColumn("order_date", F.to_date(F.from_utc_timestamp("placed_at", "Asia/Kolkata")))
         .dropDuplicates(["order_id"]))
if not spark.catalog.tableExists("silver_orders"):
    src.write.format("delta").partitionBy("order_date").saveAsTable("silver_orders")
else:
    (DeltaTable.forName(spark, "silver_orders").alias("t")
       .merge(src.alias("s"), "t.order_id = s.order_id")
       .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())

# Gold for Power BI (Direct Lake reads these Delta tables directly)
(spark.table("silver_orders").where("status = 'delivered'")
   .groupBy("order_date", "city").agg(F.count("*").alias("orders"), F.sum("amount").alias("revenue"))
   .write.format("delta").mode("overwrite").saveAsTable("gold_daily_city"))

# Maintenance: compact small files; V-Order is Fabric's write-time optimization for fast reads
spark.sql("OPTIMIZE silver_orders VORDER")
spark.sql("VACUUM silver_orders RETAIN 168 HOURS")

# Tell the pipeline how many rows we wrote (read with @activity('Notebook').output.result.exitValue)
notebookutils.notebook.exit(str(spark.table("gold_daily_city").count()))  # noqa: F821

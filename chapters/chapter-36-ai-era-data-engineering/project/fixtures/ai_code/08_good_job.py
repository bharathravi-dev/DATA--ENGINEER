# "PySpark job to clean reviews" (reviewed, fine)
import os

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.config("spark.sql.sources.partitionOverwriteMode", "dynamic").getOrCreate()
password = os.environ["DB_PASSWORD"]
schema = "review_id STRING, city STRING, rating INT, text STRING, review_date DATE"
reviews = spark.read.schema(schema).option("header", True).csv("s3://foodrun-raw/reviews/")
clean = reviews.withColumn("city", F.upper("city")).dropDuplicates(["review_id"])
clean.write.mode("overwrite").partitionBy("review_date").parquet("s3://foodrun-silver/reviews/")

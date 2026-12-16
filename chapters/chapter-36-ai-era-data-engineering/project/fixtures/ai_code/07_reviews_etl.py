# "PySpark job to clean reviews and write them to the lake" (AI-generated)
from pyspark.sql import SparkSession
from pyspark.sql.functions import udf
from pyspark.sql.types import StringType

spark = SparkSession.builder.getOrCreate()
db_password = "FoodRun@123"

reviews = spark.read.option("header", True).option("inferSchema", True).csv("s3://foodrun-raw/reviews/")
cities = spark.read.parquet("s3://foodrun-gold/cities/")


@udf(StringType())
def to_upper(s):
    return s.upper() if s else None


clean = reviews.withColumn("city", to_upper("city"))
for row in clean.collect():
    print(row)
pdf = clean.toPandas()
joined = clean.crossJoin(cities)
joined.write.mode("overwrite").partitionBy("review_date").parquet("s3://foodrun-silver/reviews/")

"""AWS Glue PySpark job skeleton (Glue 5.x). ⚠️ NOT RUN: needs the Glue runtime (awsglue is not on PyPI)."""
import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext

args = getResolvedOptions(sys.argv, ["JOB_NAME", "run_date"])
glue = GlueContext(SparkContext.getOrCreate())
spark = glue.spark_session
job = Job(glue)
job.init(args["JOB_NAME"], args)   # enables job bookmarks (Glue's built-in incremental state)

orders = glue.create_dynamic_frame.from_catalog(database="foodrun_raw", table_name="orders",
                                                transformation_ctx="orders")  # ctx name = bookmark key
df = orders.toDF().filter(f"order_date = '{args['run_date']}'")
df.write.mode("overwrite").partitionBy("order_date").parquet("s3://foodrun-lake/bronze/orders/")
job.commit()                        # saves the bookmark only if the job succeeds

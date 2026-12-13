"""Shared bits for the local scripts: paths and one SparkSession.

On Databricks you never build a SparkSession: every notebook already has one
called `spark`. On your laptop you make your own, which is all this file does.
"""
import os

from pyspark.sql import SparkSession

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANDING = os.path.join(PROJECT, "data", "landing", "orders")
RESTAURANTS_CSV = os.path.join(PROJECT, "data", "reference", "restaurants.csv")
LAKE = os.path.join(PROJECT, "lake")
BRONZE = os.path.join(LAKE, "bronze", "orders")
CHECKPOINT = os.path.join(LAKE, "_checkpoints", "bronze_orders")
SILVER = os.path.join(LAKE, "silver", "orders")
QUARANTINE = os.path.join(LAKE, "silver", "orders_quarantine")
GOLD = os.path.join(LAKE, "gold")


def get_spark(app_name):
    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[2]")                           # 2 cores on your laptop
        .config("spark.sql.shuffle.partitions", "4")  # small data, few partitions
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark

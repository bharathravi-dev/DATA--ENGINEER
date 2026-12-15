"""Gold: small, business-ready tables that a dashboard can read directly.

    daily_city_revenue      one row per day and city: delivered orders, revenue, average order
    restaurant_leaderboard  delivered revenue per restaurant, ranked
    payment_mix             share of delivered orders per payment method
"""
import os

from pyspark.sql import Window
from pyspark.sql import functions as F

from common import GOLD, SILVER, get_spark


def show(title, df):
    print(f"\n== {title} ==")
    df.show(50, truncate=False)


def main():
    spark = get_spark("foodrun-gold")
    delivered = spark.read.parquet(SILVER).where("status = 'DELIVERED'")

    daily_city = (
        delivered.groupBy("order_date", "city")
        .agg(F.count("*").alias("orders"),
             F.sum("total_amount").alias("revenue"),
             F.round(F.avg("total_amount"), 1).alias("avg_order"))
        .orderBy("order_date", "city")
    )

    leaderboard = (
        delivered.groupBy("restaurant_name", "city")
        .agg(F.count("*").alias("orders"), F.sum("total_amount").alias("revenue"))
        .withColumn("rank", F.dense_rank().over(Window.orderBy(F.col("revenue").desc())))
        .orderBy("rank")
    )

    total = delivered.count()
    payment_mix = (
        delivered.groupBy("payment_method").count()
        .withColumn("pct", F.round(F.col("count") * 100 / F.lit(total), 1))
        .orderBy(F.col("count").desc())
    )

    for name, df in (("daily_city_revenue", daily_city),
                     ("restaurant_leaderboard", leaderboard),
                     ("payment_mix", payment_mix)):
        df.write.mode("overwrite").parquet(os.path.join(GOLD, name))
        show(name, df)
    spark.stop()


if __name__ == "__main__":
    main()

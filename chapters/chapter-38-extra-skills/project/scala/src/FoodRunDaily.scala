//> using scala 2.13.16
//> using dep org.apache.spark::spark-sql:4.0.1
// The two directives above let you run this file with scala-cli on your laptop:
//   scala-cli run src/FoodRunDaily.scala -- ../data/orders_1000000.parquet out/scala
// build.sh compiles it with plain scalac instead (same result).

import org.apache.spark.sql.{Dataset, SparkSession}
import org.apache.spark.sql.expressions.Window
import org.apache.spark.sql.functions._

// A case class gives you a typed Dataset: the compiler checks field names and types.
case class Order(order_id: Long, restaurant_id: Int, city: String, rider_id: Int, status: String,
                 amount: Double, placed_ts: java.sql.Timestamp, delivery_min: Option[Double])

object FoodRunDaily {
  def main(args: Array[String]): Unit = {
    val input  = if (args.length > 0) args(0) else "../data/orders_1000000.parquet"
    val output = if (args.length > 1) args(1) else "out/scala"

    val spark = SparkSession.builder()
      .master("local[*]").appName("foodrun-daily-scala")
      .config("spark.ui.enabled", "false")
      .config("spark.sql.session.timeZone", "UTC")
      .config("spark.sql.shuffle.partitions", "8")
      .getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    import spark.implicits._ // gives you $"col", .as[Order], toDF on Seq

    // 1. Typed read: .as[Order] maps columns to the case class by name
    val orders: Dataset[Order] = spark.read.parquet(input).as[Order]

    // 2. A typed filter is plain Scala (a lambda); a column filter can be pushed into the Parquet scan.
    //    Prefer the column version in real jobs. Both are shown so you can read either.
    val deliveredTyped = orders.filter(o => o.status == "delivered")
    val delivered = orders.filter($"status" === "delivered")

    // 3. Daily city metrics: the same query as the Python, DuckDB and Polars versions
    val daily = delivered
      .groupBy(date_format($"placed_ts", "yyyy-MM-dd").as("day"), $"city")
      .agg(count(lit(1)).as("orders"), round(sum($"amount"), 2).as("revenue"),
           round(avg($"delivery_min"), 3).as("avg_min"))
      .orderBy($"day", $"city")

    // 4. Top 3 restaurants per city with a window
    val w = Window.partitionBy($"city").orderBy($"revenue".desc, $"restaurant_id")
    val top3 = delivered
      .groupBy($"city", $"restaurant_id").agg(round(sum($"amount"), 2).as("revenue"))
      .withColumn("rnk", row_number().over(w))
      .filter($"rnk" <= 3)

    // 5. Option[Double] is how Scala represents a nullable column: map over it, never .get it
    val slow = deliveredTyped.filter(_.delivery_min.exists(_ > 60)).count()

    daily.write.mode("overwrite").parquet(s"$output/daily_city")
    top3.write.mode("overwrite").parquet(s"$output/top_restaurants")
    println(s"scala: daily_city=${daily.count()} rows, top_restaurants=${top3.count()} rows, deliveries over 60 min=$slow")
    spark.stop()
  }
}

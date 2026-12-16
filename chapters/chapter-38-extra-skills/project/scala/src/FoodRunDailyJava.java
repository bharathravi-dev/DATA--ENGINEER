// The same daily-city query in Java. Java Spark code is common in older enterprise codebases
// and in teams that share libraries with Java services. Read it next to the Scala version.

import static org.apache.spark.sql.functions.*;

import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

public class FoodRunDailyJava {
    public static void main(String[] args) {
        String input = args.length > 0 ? args[0] : "../data/orders_1000000.parquet";
        String output = args.length > 1 ? args[1] : "out/java";

        SparkSession spark = SparkSession.builder()
                .master("local[*]").appName("foodrun-daily-java")
                .config("spark.ui.enabled", "false")
                .config("spark.sql.session.timeZone", "UTC")
                .config("spark.sql.shuffle.partitions", "8")
                .getOrCreate();
        spark.sparkContext().setLogLevel("ERROR");

        // Java has no case classes or $"col" syntax: use Dataset<Row> and col("...")
        Dataset<Row> delivered = spark.read().parquet(input).filter(col("status").equalTo("delivered"));

        Dataset<Row> daily = delivered
                .groupBy(date_format(col("placed_ts"), "yyyy-MM-dd").as("day"), col("city"))
                .agg(count(lit(1)).as("orders"),
                     round(sum(col("amount")), 2).as("revenue"),
                     round(avg(col("delivery_min")), 3).as("avg_min"))
                .orderBy(col("day"), col("city"));

        daily.write().mode("overwrite").parquet(output + "/daily_city");
        System.out.println("java: daily_city=" + daily.count() + " rows");
        spark.stop();
    }
}

# 01: Spark in Scala and Java (a reading-first primer)

> **Goal:** read and change a Scala or Java Spark job with confidence, and write a small one. You do not need to become a Scala developer. Many banks, telecoms and older Databricks shops still have Scala jobs, and interviews for those teams ask about them.

## 1. Why this matters
- PySpark is the default in 2026, but Spark itself is written in Scala. Spark's own docs, many libraries (Delta, connectors) and a lot of production code are Scala.
- In an interview you may be shown a Scala job and asked "what does this do, and what would you change?"
- The good news: the DataFrame API is almost the same in all three languages. If you know PySpark from Chapters 8–12, you already know 80% of this.

## 2. The same query, three languages

| Step | PySpark | Scala | Java |
|---|---|---|---|
| column | `F.col("city")` | `$"city"` or `col("city")` | `col("city")` |
| equals | `F.col("s") == "x"` | `$"s" === "x"` | `col("s").equalTo("x")` |
| not equals | `!=` | `=!=` | `.notEqual(...)` |
| and / or | `&` / `\|` | `&&` / `\|\|` | `.and(...)` / `.or(...)` |
| row type | `Row` | case class (typed `Dataset[T]`) or `Row` | `Dataset<Row>` or a Java bean |
| null | `None` | `Option[T]` (`Some` / `None`) | `null` |
| lambdas | `lambda o: ...` | `o => ...` or `_.field` | `(o) -> ...` |

The full Scala job is [project/scala/src/FoodRunDaily.scala](project/scala/src/FoodRunDaily.scala). The key part:

```scala
case class Order(order_id: Long, restaurant_id: Int, city: String, rider_id: Int, status: String,
                 amount: Double, placed_ts: java.sql.Timestamp, delivery_min: Option[Double])

val orders: Dataset[Order] = spark.read.parquet(input).as[Order]
val delivered = orders.filter($"status" === "delivered")

val daily = delivered
  .groupBy(date_format($"placed_ts", "yyyy-MM-dd").as("day"), $"city")
  .agg(count(lit(1)).as("orders"), round(sum($"amount"), 2).as("revenue"),
       round(avg($"delivery_min"), 3).as("avg_min"))
  .orderBy($"day", $"city")
```

The Java version ([FoodRunDailyJava.java](project/scala/src/FoodRunDailyJava.java)) is the same query with `col(...)` everywhere and no case class.

## 3. Five Scala ideas you must recognise
1. **`val` vs `var`.** `val` cannot be reassigned. Spark code is almost all `val`.
2. **Case classes.** A small immutable record. `.as[Order]` turns a DataFrame into a typed `Dataset[Order]`, so a typo in a field name fails at compile time, not at 3 a.m.
3. **`Option[T]`.** A nullable column. Use `.exists(_ > 60)`, `.getOrElse(0.0)` or `.map(...)`. Never `.get`: it throws on `None`.
4. **`import spark.implicits._`.** Brings in `$"col"`, `.as[T]` and `.toDF` on a `Seq`. If `$"x"` does not compile, this import is missing.
5. **`object X { def main(...) }`.** The entry point, like `if __name__ == "__main__"`.

## 4. Typed lambda vs column expression (the interview favourite)
```scala
val a = orders.filter(o => o.status == "delivered")   // typed lambda: Spark sees a black box
val b = orders.filter($"status" === "delivered")       // column expression: Catalyst understands it
```
Both give the same rows. But Spark cannot look inside the lambda, so in `a` it cannot push the filter into the Parquet scan and it must deserialize every row into an `Order` object first. Use column expressions in real jobs; use typed lambdas only for logic you cannot express with columns. This is the same reason a Python UDF is slower than a built-in function (Chapter 11).

## 5. Building and running
Real projects use **sbt** (or Maven/Gradle) and `spark-submit` an assembly ("fat") jar. [project/scala/build.sbt](project/scala/build.sbt) shows the usual setup: Spark marked `% "provided"` because the cluster already has it.

For this chapter, [project/scala/build.sh](project/scala/build.sh) skips sbt so it works offline: it fetches the Scala 2.13 compiler with coursier and compiles against the Spark jars that `pip install pyspark` already downloaded. Real output:

```
== run Scala
scala: daily_city=150 rows, top_restaurants=15 rows, deliveries over 60 min=12103
== run Java
java: daily_city=150 rows
== compare with PySpark
scala: 150 rows, identical to PySpark
java: 150 rows, identical to PySpark
```

Gotchas we hit:
- **Scala version must match Spark's.** Spark 4.x is built for Scala 2.13 only. A jar compiled for 2.12 fails with `NoSuchMethodError`.
- **Java 17/21 needs `--add-opens`.** `spark-submit` adds them for you; plain `java -cp` does not, and you get `IllegalAccessError ... sun.nio.ch`.
- **`javac -proc:none`.** Without it, newer JDKs warn about annotation processors found on Spark's classpath.
- `scala-cli` is the easiest way to run one file on a laptop (`//> using` lines at the top of the file), but it needs internet to download its own runtime.

## 6. When would you choose Scala today?
| Choose Scala/Java when | Stay with PySpark when |
|---|---|
| The team and existing code are Scala | New project, mixed-skill team |
| You write a Spark library, connector or custom data source | You write pipelines |
| You need typed Datasets or heavy row-by-row logic without UDF overhead | Built-in functions cover the logic (they usually do) |
| You use the Spark Structured Streaming APIs that only Scala exposes well (`mapGroupsWithState` style) | PySpark 4's `transformWithStateInPandas` is enough |

Performance of DataFrame code is the same in all three languages: they all compile to the same plan. The difference only shows up with UDFs and typed lambdas.

## 7. Check yourself
- Why does `orders.filter(o => o.status == "delivered")` read more data than `orders.filter($"status" === "delivered")`?
- What does `delivery_min: Option[Double]` tell you about the column?
- A Scala job fails on the cluster with `NoSuchMethodError: scala.collection...`. What is your first guess?

---

**Next:** [02: Single-node engines: Polars, DuckDB and Arrow](02-single-node-engines-polars-duckdb-arrow.md)

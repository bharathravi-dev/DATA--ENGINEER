// sbt build for the Scala and Java examples (the usual way on a laptop or in CI).
//   sbt "runMain FoodRunDaily ../data/orders_1000000.parquet out/scala"
//   sbt package      -> target/scala-2.13/foodrun-spark_2.13-0.1.jar for spark-submit
ThisBuild / scalaVersion := "2.13.16"   // Spark 4.0 is built for Scala 2.13 only
ThisBuild / version := "0.1"

lazy val root = (project in file("."))
  .settings(
    name := "foodrun-spark",
    Compile / scalaSource := baseDirectory.value / "src",
    Compile / javaSource := baseDirectory.value / "src",
    // "provided": the cluster already has Spark; do not bundle it into your jar
    libraryDependencies += "org.apache.spark" %% "spark-sql" % "4.0.1" % "provided",
    run / fork := true,
    Compile / run := Defaults.runTask(Compile / fullClasspath, Compile / run / mainClass, Compile / run / runner).evaluated
  )

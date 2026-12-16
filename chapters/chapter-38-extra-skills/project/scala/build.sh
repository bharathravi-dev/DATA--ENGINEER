#!/usr/bin/env bash
# Compile and run the Scala and Java examples without sbt, using the Spark jars that pip installed
# with PySpark (they include scala-library 2.13), then check both against the Python result.
# Needs: a JDK 17 or 21 (java, javac), and coursier OR scala-cli to fetch the Scala compiler.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-../.venv/bin/python}
SPARK_JARS=${SPARK_JARS:-$("$PY" -c 'import pyspark, os; print(os.path.join(os.path.dirname(pyspark.__file__), "jars"))')}
CS=${COURSIER:-coursier}
SCALAC_CP=$("$CS" fetch --classpath org.scala-lang:scala-compiler:2.13.16)
DATA=${1:-../data/orders_1000000.parquet}
mkdir -p classes
echo "== compile Scala";  java -cp "$SCALAC_CP" scala.tools.nsc.Main -usejavacp -classpath "$SPARK_JARS/*" -d classes src/FoodRunDaily.scala
echo "== compile Java";   javac -proc:none -cp "$SPARK_JARS/*" -d classes src/FoodRunDailyJava.java
# Spark on Java 17+ needs these opens (spark-submit adds them for you)
OPENS="--add-opens=java.base/java.nio=ALL-UNNAMED --add-opens=java.base/sun.nio.ch=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED"
echo "== run Scala";      java $OPENS -cp "classes:$SPARK_JARS/*" FoodRunDaily "$DATA" out/scala 2>/dev/null | grep '^scala:'
echo "== run Java";       java $OPENS -cp "classes:$SPARK_JARS/*" FoodRunDailyJava "$DATA" out/java 2>/dev/null | grep '^java:'
echo "== compare with PySpark"; "$PY" compare_outputs.py "$DATA" 2>/dev/null

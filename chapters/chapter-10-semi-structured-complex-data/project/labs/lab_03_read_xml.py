"""Lab for lesson 03: reading XML with the built-in XML data source (new in Spark 4.0)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pyspark.sql import functions as F
from pyspark.sql import Window  # noqa: F401

from common import *  # noqa: F401,F403

spark = get_spark("lab03")
d = os.path.join(WORK, "xml"); os.makedirs(d, exist_ok=True)
xml = os.path.join(d, "menus.xml")
with open(xml, "w") as f:
    f.write("""<?xml version="1.0"?>
<menus>
  <restaurant id="4" city="Mumbai">
    <name>Slice Street</name>
    <item sku="PZ-MARG"><name>Margherita</name><price currency="INR">299</price><veg>true</veg></item>
    <item sku="PZ-FARM"><name>Farmhouse</name><price currency="INR">399</price><veg>true</veg></item>
    <item sku="PZ-COKE"><name>Coke</name><price currency="INR">60</price></item>
  </restaurant>
  <restaurant id="1" city="Hyderabad">
    <name>Biryani Junction</name>
    <item sku="BR-CHK"><name>Chicken Biryani</name><price currency="INR">320</price><veg>false</veg></item>
  </restaurant>
  <restaurant id="9" city="Pune">
    <name>Broken Row
  </restaurant>
</menus>""")

print("== 1. rowTag = restaurant ==")
df = spark.read.format("xml").option("rowTag", "restaurant").load(xml)
df.printSchema()
df.select("_id", "_city", "name", F.size("item").alias("n_items")).show(truncate=False)

print("== 2. Attributes become _columns, element text with attributes becomes _VALUE ==")
items = df.select("_id", F.explode("item").alias("it")).select(
    F.col("_id").alias("restaurant_id"), "it._sku", "it.name", F.col("it.price._VALUE").alias("price"),
    F.col("it.price._currency").alias("currency"), "it.veg")
items.show(truncate=False)

print("== 3. rowTag = item (one row per item, parent context lost) ==")
spark.read.format("xml").option("rowTag", "item").load(xml).select("_sku", "name", "price._VALUE").show()

print("== 4. from_xml on a string column (XML inside a CSV/Kafka value) ==")
s = spark.createDataFrame([("<p><sku>UD-DOSA</sku><qty>2</qty></p>",)], "payload STRING")
s.select(F.from_xml("payload", "sku STRING, qty INT").alias("p")).select("p.*").show()
spark.stop()

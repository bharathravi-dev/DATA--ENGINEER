# 03: Reading XML

> XML is still everywhere in enterprise integration: banking (ISO 20022), insurance, government, supplier catalogues, SOAP APIs. Until Spark 4.0 you needed the external `spark-xml` package; **Spark 4.0 reads XML natively** (`format("xml")`). The lab reads a FoodRun restaurant menu feed.

## What you'll learn
- `rowTag`: which element becomes a row
- How attributes, repeated elements and text-with-attributes map to columns
- Corrupt XML, and `from_xml` for XML inside a string column

**Lab:** [project/labs/lab_03_read_xml.py](project/labs/lab_03_read_xml.py) · output in [results/labs/lab_03_read_xml.txt](project/results/labs/lab_03_read_xml.txt)

---

## 1. The file

```xml
<menus>
  <restaurant id="4" city="Mumbai">
    <name>Slice Street</name>
    <item sku="PZ-MARG"><name>Margherita</name><price currency="INR">299</price><veg>true</veg></item>
    <item sku="PZ-FARM">...</item>
    <item sku="PZ-COKE"><name>Coke</name><price currency="INR">60</price></item>
  </restaurant>
  <restaurant id="1" city="Hyderabad"> ... </restaurant>
  <restaurant id="9" city="Pune"><name>Broken Row </restaurant>     <!-- malformed -->
</menus>
```

## 2. rowTag

```python
df = spark.read.format("xml").option("rowTag", "restaurant").load("menus.xml")
```
```
root
 |-- _city: string
 |-- _corrupt_record: string
 |-- _id: long
 |-- item: array<struct<_sku: string, name: string, price: struct<_VALUE: long, _currency: string>, veg: boolean>>
 |-- name: string

|_id |_city    |name            |n_items|
|4   |Mumbai   |Slice Street    |3      |
|1   |Hyderabad|Biryani Junction|1      |
|NULL|NULL     |NULL            |NULL   |     <- the broken restaurant, raw text in _corrupt_record
```

The mapping rules:
| XML | Spark |
|---|---|
| Element named by `rowTag` | One row |
| Attribute `id="4"` | Column `_id` (prefix set by `attributePrefix`, default `_`) |
| Child element | Column (struct if it has children) |
| Element repeated (`<item>` × 3) | `array` |
| Element with text **and** attributes (`<price currency="INR">299</price>`) | `struct<_VALUE, _currency>` (`valueTag`) |
| Missing element (`<veg>` on Coke) | NULL |

> **Gotcha:** an element that appears **once** in the sample is inferred as a struct, and the same element appearing twice elsewhere is an array. Biryani Junction has one `<item>`, but because another restaurant had three, `item` is an array for both. With a declared schema you decide.

## 3. Flatten to one row per item

```python
df.select("_id", F.explode("item").alias("it")).select(
    F.col("_id").alias("restaurant_id"), "it._sku", "it.name",
    F.col("it.price._VALUE").alias("price"), F.col("it.price._currency").alias("currency"), "it.veg")
```
```
|restaurant_id|_sku   |name           |price|currency|veg  |
|4            |PZ-MARG|Margherita     |299  |INR     |true |
|4            |PZ-COKE|Coke           |60   |INR     |NULL |
|1            |BR-CHK |Chicken Biryani|320  |INR     |false|
```
Setting `rowTag` to `item` instead gives one row per item directly, but the parent's `id` and `city` are lost. Pick the row tag at the level that keeps the context you need, then explode.

## 4. XML inside a column
```python
s.select(F.from_xml("payload", "sku STRING, qty INT").alias("p")).select("p.*")
# |UD-DOSA|2|
```
Also `schema_of_xml` and `to_xml`, mirroring the JSON functions (lesson 07).

## 5. Practical notes
- XML files are read whole (like multi-line JSON): large single files = one task. Spark 4.0's reader can split some files on the row tag ⚠️ VERIFY on your data.
- Use `rowValidationXSDPath` to validate rows against an XSD.
- Namespaces (`<ns:item>`) are kept in names unless you configure them; aliasing is usually easiest.
- On Spark 3.x or older Databricks runtimes, use the `com.databricks:spark-xml` package with the same options.

## Try it
1. Read with `rowTag="item"` and filter items under ₹100.
2. Change `attributePrefix` to `attr_`. What are the column names now?
3. Declare a schema where `item` is an array and read a file where every restaurant has one item.

## Key takeaways
- Spark 4.0 reads XML natively: `format("xml").option("rowTag", ...)`.
- Attributes → `_attr` columns, repeated elements → arrays, text with attributes → `_VALUE`.
- Choose the row tag that keeps parent context; explode below it.

Next: [04: Structs, arrays and maps](04-struct-array-map.md)

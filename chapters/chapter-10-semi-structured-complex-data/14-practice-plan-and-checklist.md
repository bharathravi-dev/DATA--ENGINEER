# 14: Practice Plan and Checklist

## 5-day plan (about 1.5 hours a day)
| Day | Do | Check yourself |
|---|---|---|
| 1 | Lessons 01–03, labs 01 and 03. Exercises 1, 2, 17 | Explain struct vs map and why inference picked a struct |
| 2 | Lessons 04–05, labs 04–05. Exercises 3–8 | `explode` vs `explode_outer` with numbers; the cross-product bug |
| 3 | Lessons 06–07, labs 06–07. Exercises 12–13 | Write `flatten()` from memory; explain why `schema_of_json` lost fields |
| 4 | Lessons 08–09, labs 08–09. Exercises 9–11, 14–16 | Basket total with `aggregate`; ordered `collect_list` |
| 5 | Lesson 10 mini project + one "Extend it". Interview questions out loud | Explain the run stats and the drift report |

## Roadmap checklist (Chapter 10)

### 10.1 Semi-structured data 🎓
- [ ] Reading nested JSON, multiline JSON → [01](01-reading-nested-and-multiline-json.md)
- [ ] XML parsing → [03](03-reading-xml.md)
- [ ] Schema inference vs explicit schema → [02](02-schema-inference-vs-explicit.md)

### 10.2 Complex data types 🎓
- [ ] `StructType`, `ArrayType`, `MapType` → [04](04-struct-array-map.md)
- [ ] `explode`, `explode_outer`, `posexplode` → [05](05-explode-family.md)
- [ ] Flattening deeply nested JSON (write a generic flatten function) → [06](06-flattening-nested-json.md)
- [ ] `from_json`, `to_json`, `get_json_object` → [07](07-json-functions-and-variant.md)
- [ ] Higher-order functions: `transform`, `filter`, `aggregate` → [08](08-higher-order-functions.md)
- [ ] `collect_list`, `collect_set` → [09](09-collect-list-and-set.md)

### Extra
- [ ] VARIANT type (Spark 4.0) → [07](07-json-functions-and-variant.md)
- [ ] Schema drift detection → [02](02-schema-inference-vs-explicit.md), [10](10-mini-project-foodrun-events.md)
- [ ] Built and ran the mini project → [10](10-mini-project-foodrun-events.md)

## Ready for Chapter 11 when you can...
- Read nested JSON with a hand-written schema, including a map
- Explode to item level without losing empty baskets
- Write a generic flatten and explain when not to use it
- Compute per-row array metrics with HOFs instead of explode + groupBy
- Explain VARIANT vs `from_json` vs `get_json_object`

Next chapter: [Chapter 11: Spark Performance Tuning](../chapter-11-spark-performance-tuning/README.md)

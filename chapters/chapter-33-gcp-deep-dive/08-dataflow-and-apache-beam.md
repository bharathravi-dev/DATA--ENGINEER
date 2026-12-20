# 08: Dataflow and Apache Beam

> Apache Beam is one programming model for batch and streaming; Dataflow is Google's serverless runner for it. You write a pipeline of transforms; Dataflow provisions workers, autoscales, rebalances hot keys and handles exactly-once state for you.

**Code:** [project/labs/lab_06_beam_batch.py](project/labs/lab_06_beam_batch.py), [project/labs/lab_07_beam_streaming_windows.py](project/labs/lab_07_beam_streaming_windows.py) · **Real:** [gcp_real/dataflow_run.sh](project/gcp_real/dataflow_run.sh)

---

## 1. Beam in five words
| Word | Meaning | Example |
|---|---|---|
| Pipeline | The graph | `with beam.Pipeline(options) as p:` |
| PCollection | A (possibly unbounded) dataset | Lines of a file, messages of a subscription |
| PTransform | A step | `Map`, `Filter`, `FlatMap`, `ParDo(DoFn)`, `GroupByKey`, `CombinePerKey` |
| Runner | Where it runs | DirectRunner (local), DataflowRunner, Flink, Spark |
| Windowing | How an unbounded stream is cut into finite groups | Fixed, sliding, session, global |

## 2. Batch, with dead letters (lab 06)
```python
parsed = (p | beam.io.ReadFromText(src)
            | beam.ParDo(Parse()).with_outputs("dead", main="good"))   # bad lines go to a side output
(parsed.good | beam.Filter(lambda o: o["status"] == "delivered")
             | beam.Map(lambda o: ((o["order_date"], o["city"]), (o["total"], 1)))
             | beam.CombinePerKey(...) | beam.io.WriteToText(...))
(parsed.dead | beam.io.WriteToText(dead_path))
```
```
dead letters: 3
    {"raw": "{\"order_id\": 9999, \"items\": [", "error": "JSONDecodeError"}
    {"raw": "{\"order_id\": 9998, \"status\": \"delivered\"}", "error": "KeyError"}
    {"raw": "not json at all", "error": "JSONDecodeError"}
28 rows; total ₹719,627.00 from 961 delivered orders; matches pandas: True
```
One bad line must never kill a job that's processing millions. Tag it, write it somewhere you can inspect and replay, and count it.

## 3. Streaming: event time, watermarks, triggers (lab 07)
- **Event time** is when it happened; **processing time** is when you saw it. Mobile apps send events minutes or hours late.
- The **watermark** is the runner's estimate that "all events up to time T have arrived".
- A **trigger** decides when a window emits: at the watermark (ON_TIME), early (speculative), and late (for each late element).
- **Allowed lateness** says how long to keep a window's state after the watermark passes; later data is dropped.
- **Accumulation mode**: *accumulating* re-emits the full total (the sink must upsert); *discarding* emits only the change (the sink must add).
```
window 19:00-19:10  Chennai  1  ON_TIME
window 19:00-19:10  Pune     3  ON_TIME
window 19:00-19:10  Pune     4  LATE
window 19:10-19:20  Pune     1  ON_TIME
```
Pune really had 5 orders in that window: 19:07 arrived late but within 5 minutes of allowed lateness (a LATE pane brought it to 4), and 19:05 arrived after that and was dropped. Exercise 6 raises allowed lateness to 10 minutes and gets the true 5. Streaming answers are provisional; a batch job over complete data is the source of truth for finance.

## 4. Dataflow features worth naming
| Feature | One line |
|---|---|
| Autoscaling, dynamic work rebalancing | Splits slow work across workers automatically |
| Streaming Engine, Dataflow Shuffle | State and shuffle move off workers: smaller workers, faster autoscaling |
| Exactly-once vs at-least-once streaming mode | At-least-once is cheaper when the sink dedupes anyway |
| **Flex Templates**, Google-provided templates | Parameterised jobs (Pub/Sub → BigQuery, GCS → BigQuery) without writing code |
| Dataflow Prime | Vertical autoscaling, right-fitting resources per step |
| `RunInference`, ML transforms | Model inference inside the pipeline |
| Update / drain | Replace a running streaming job without losing state, or finish in-flight work and stop |
| Beam SQL, YAML pipelines | Pipelines without Python/Java for simple cases |

## 5. Dataflow, Dataproc or BigQuery SQL?
| Choose | When |
|---|---|
| BigQuery SQL (scheduled, Dataform, continuous queries) | Data is in BigQuery and the logic is SQL |
| Dataflow | Streaming with windows, state and late data; or batch you want serverless with no cluster |
| Dataproc / Serverless Spark | Existing Spark code, Spark ML, a team that knows Spark, lakehouse on Iceberg |

## Check yourself
1. What is a watermark and what happens to an element that arrives after watermark + allowed lateness?
2. Accumulating vs discarding: what must the sink do in each case?
3. Why tag bad records instead of letting the exception fail the job?

---

**Next:** [09: Dataproc, Serverless Spark, Datastream and Kafka](09-dataproc-spark-and-cdc.md)

# 02: The DataStream API

> The DataStream API is a pipeline of transformations on an unbounded stream: **sources → transformations → sinks**. The key idea is `key_by`: it partitions the stream so that everything about one key (one city, one order, one customer) is processed by the same subtask, which is what makes keyed state possible.

**Code:** [project/labs/lab_02_datastream_basics.py](project/labs/lab_02_datastream_basics.py) · **Output:** [results/lab_02_datastream_basics.txt](project/results/lab_02_datastream_basics.txt) (PyFlink 2.2 mini-cluster)

---

## 1. The lab
```
1) 1049 events in, 361 'placed' kept; reduce emitted 361 running totals (one per input record: a stream never 'finishes' a group)
   Bengaluru  final ₹ 56,192.00 from 127 orders  (127 updates)
   Chennai    final ₹ 37,437.00 from  93 orders  (93 updates)
   Hyderabad  final ₹ 39,598.00 from  82 orders  (82 updates)
   Pune       final ₹ 26,374.00 from  59 orders  (59 updates)
   matches Python: True. But only 352 distinct orders: 9 'placed' events were sent twice and counted twice (lab 04 removes them with keyed state)
2) key_by sends each key to exactly one subtask (parallelism 2):
   Bengaluru  -> subtask [1]
   Chennai    -> subtask [0]
   Hyderabad  -> subtask [0]
   Pune       -> subtask [1]
3) execution plan, nodes and how data moves between them:
   [14] Source: Collection Source                      parallelism 1  input: -
   [24] Filter, Map, _stream_key_by_map_operator       parallelism 2  input: REBALANCE
   [25] Reduce, Map                                    parallelism 2  input: HASH
   [21] Sink: Print to Std. Out                        parallelism 2  input: FORWARD
```
Three lessons in one output:
- A streaming `reduce` emits an **updated result per input**, not one final answer. Downstream systems must treat outputs as updates (lesson 06 calls this a changelog).
- At-least-once inputs mean duplicates: 9 orders were counted twice. Deduplication is your job (lessons 04 and 06).
- Filter and Map were **chained** into one task; `key_by` created a **HASH** edge, a network shuffle. Shuffles cost serialization and network; design pipelines with as few as possible.

## 2. The code
```python
env = StreamExecutionEnvironment.get_execution_environment()
env.set_parallelism(2)
src = env.from_collection(events, type_info=Types.TUPLE([Types.STRING(), Types.DOUBLE(), Types.STRING()]))
running = (src.filter(lambda e: e[2] == "placed")
              .map(lambda e: (e[0], e[1], 1), output_type=Types.TUPLE([Types.STRING(), Types.DOUBLE(), Types.INT()]))
              .key_by(lambda e: e[0], key_type=Types.STRING())
              .reduce(lambda a, b: (a[0], a[1] + b[1], a[2] + b[2])))
running.execute_and_collect("lab02")
```
In production the source is Kafka (`KafkaSource.builder()...`) and the sink is Kafka, a lakehouse table or a database.

## 3. Transformations
| Operation | What it does |
|---|---|
| `map`, `flat_map`, `filter` | One-to-one, one-to-many, keep/drop |
| `key_by` | Partition by key; enables keyed state and keyed windows |
| `reduce`, `sum`, `min_by` | Rolling aggregation per key |
| `window(...)` + `reduce/aggregate/process` | Aggregate per key per window (lesson 03) |
| `process(KeyedProcessFunction)` | Anything: state, timers, side outputs (lesson 04) |
| `union`, `connect` | Merge streams of the same type / of two types (e.g. events + rules) |
| Broadcast state | Send a small, changing stream (rules, config) to every subtask |
| Async I/O | Call an external service without blocking (enrichment, LLM calls; PyFlink async functions in 2.2) |
| Side outputs | Extra outputs from one operator (late data, bad records) |

## 4. Types and serialization
Declare types (`Types.TUPLE`, `Types.ROW_NAMED`, POJOs in Java). Flink then uses efficient serializers; generic types fall back to Kryo (slow, and a state-compatibility risk on upgrades: Flink 2.x moved from Kryo 2 to 5). In Python, declare `output_type` on every operator, or Flink pickles objects.

## 5. PyFlink vs Java
PyFlink runs your Python functions in a separate Python process next to the JVM (via Apache Beam's portability layer). SQL and Table API operations run in the JVM at full speed; Python UDFs and DataStream functions pay a cross-process cost and process records in **bundles**. Lab 03 had to set `python.fn-execution.bundle.size = 1` so watermarks moved per record for the demo. For heavy production DataStream jobs, Java is still the norm; for SQL-first pipelines with some Python logic, PyFlink is fine.

## Check yourself
1. Why did the reduce emit 361 results instead of 4?
2. What turns a FORWARD edge into a HASH edge, and why do you care?
3. Where would you put deduplication in this pipeline?

---

**Next:** [03: Event Time, Watermarks and Windows](03-time-watermarks-windows.md)

# 06: MapReduce ⭐

> HDFS (lesson 5) stores FoodRun's orders as blocks spread over many machines. How do you *compute* on them, for example "orders per city", without first copying everything to one machine? MapReduce answers that: send a small program to every block, let each machine do its part, then combine the parts. In this lesson you run a real MapReduce job on your laptop with three short Python scripts, then watch each phase in a simulator.

## What you'll learn
- The two steps you write yourself, **map** and **reduce**, and the **shuffle** that Hadoop does between them
- The full set of phases, from input split to output file
- What a **combiner** is, when it is safe, and how much network traffic it saves
- How keys are sent to reducers (the **partitioner**), and why one hot key can slow down a whole job
- How to run your Python scripts on a real cluster with **Hadoop Streaming**
- Why MapReduce is slow, which sets up lesson 8

---

## 1. The idea in one picture

Count FoodRun orders per city. Imagine the orders are spread over 3 machines:

```
          MAP                    SHUFFLE                 REDUCE
 (each machine, its own   (Hadoop moves pairs so    (one reducer per group
  block, in parallel)      each key lands in one     of keys adds them up)
                           place)
 machine 1: Bangalore 1 ┐
            Mumbai    1 │    Bangalore: 1,1,1,1,1  ──►  Bangalore 5
 machine 2: Bangalore 1 ├──► Chennai:   1,1        ──►  Chennai   2
            Hyderabad 1 │    Hyderabad: 1,1        ──►  Hyderabad 2
 machine 3: Chennai   1 ┘    Mumbai:    1,1,1      ──►  Mumbai    3
            ...
```

- **Map**: look at one record and output zero or more **(key, value)** pairs. Here: one `(city, 1)` per order.
- **Shuffle**: Hadoop collects all pairs with the **same key** and sends them to the **same reducer**. You write no code for this.
- **Reduce**: get one key and all of its values; output a result. Here: add up the 1s.

You write the two small functions. Hadoop runs them on hundreds of machines, moves the data, and restarts anything that fails. That was the big idea of the 2004 Google paper (lesson 4): **programmers write simple functions, and the framework handles the distributed part.**

---

## 2. Your first MapReduce job, on your laptop

The scripts are in [project/mapreduce/](project/mapreduce/). They follow the **Hadoop Streaming** rule: read lines from standard input, and write `key<TAB>value` lines to standard output.

### The mapper: [mapper_city_count.py](project/mapreduce/mapper_city_count.py)
```python
import sys

for line in sys.stdin:
    row = line.rstrip("\n").split(",")
    if len(row) < 10 or row[0] == "order_id":  # skip the header row and broken lines
        continue
    city = row[-8]
    print(f"{city}\t1")
```
For every order line it prints `city`, a tab, and `1`. It counts columns from the end (`row[-8]`), so the same script works on the 11-column sample file and the 10-column generated files.

### The reducer: [reducer_sum.py](project/mapreduce/reducer_sum.py)
```python
import sys

current_key, total = None, 0
for line in sys.stdin:
    key, value = line.rstrip("\n").split("\t")
    if key != current_key:
        if current_key is not None:
            print(f"{current_key}\t{total}")
        current_key, total = key, 0
    total += int(value)

if current_key is not None:
    print(f"{current_key}\t{total}")
```
The reducer relies on one promise: **its input arrives sorted by key.** All the `Bangalore` lines come together, then all the `Chennai` lines. So it keeps a running total and prints it each time the key changes. It never needs to hold every city in memory.

### Run it
From the `project/` folder:
```bash
cat data/orders_sample.csv | python3 mapreduce/mapper_city_count.py | sort | python3 mapreduce/reducer_sum.py
```
Real output:
```
Bangalore	5
Chennai	2
Hyderabad	2
Mumbai	3
```

**That pipe is MapReduce.** `cat` is reading the input, the mapper is map, `sort` is the shuffle (it puts equal keys next to each other), and the reducer is reduce. On a cluster, Hadoop runs many copies of the mapper at once, and replaces `sort` with a sort that spans many machines.

### A second job: delivered revenue per city
[mapper_city_revenue.py](project/mapreduce/mapper_city_revenue.py) changes only the map step:
```python
city, status, amount = row[-8], row[-3], row[-1]
if status == "DELIVERED":
    print(f"{city}\t{amount}")
```
The **same reducer** adds up the amounts instead of 1s. Real output on the sample: Bangalore 1377, Chennai 520, Hyderabad 796, Mumbai 2392.

**SQL comparison:** these two jobs are
```sql
SELECT city, COUNT(*)          FROM orders GROUP BY city;
SELECT city, SUM(total_amount) FROM orders WHERE status = 'DELIVERED' GROUP BY city;
```
The **map** does the `WHERE` and picks the `GROUP BY` key. The **shuffle** does the grouping. The **reduce** does the `COUNT` or `SUM`. Hive (lesson 9) turns SQL like this into MapReduce jobs for you.

---

## 3. All the phases, one at a time

The picture in section 1 hides several steps. Here they are in order:

| # | Phase | Who does it | What happens |
|---|---|---|---|
| 1 | **Input split** | Hadoop | Input files are divided into **splits**, usually one per HDFS block. **One map task per split** |
| 2 | **Record reader** | Hadoop | Turns a split into records. For text files, one record = one line |
| 3 | **Map** | **You** | Your function runs on each record and emits (key, value) pairs |
| 4 | **Combine** (optional) | **You** | A mini-reduce on each mapper's own output, before it is sent (section 4) |
| 5 | **Partition** | Hadoop | Decides which reducer each key goes to (section 5) |
| 6 | **Sort and spill** | Hadoop | Map output is buffered in memory, sorted by key, and written ("spilled") to the mapper's **local disk** |
| 7 | **Shuffle** | Hadoop | Each reducer fetches its partition from every mapper, over the network |
| 8 | **Merge** | Hadoop | The reducer merges the sorted pieces into one sorted stream |
| 9 | **Reduce** | **You** | Your function runs once per key, with all its values |
| 10 | **Output** | Hadoop | Each reducer writes one file to HDFS |

### See the phases: the simulator
[mapreduce_sim.py](project/mapreduce/mapreduce_sim.py) runs these phases in one Python process and prints what happens at each one. Real output on the 12-order sample, with 3 map tasks:

```bash
python3 mapreduce/mapreduce_sim.py data/orders_sample.csv --job count --splits 3 --show
```
```
1. SPLIT    13 lines from 1 file(s) -> 3 splits (map tasks)
   map task 0: [('Bangalore', 1), ('Bangalore', 1), ('Mumbai', 1), ('Chennai', 1)]
   map task 1: [('Bangalore', 1), ('Hyderabad', 1), ('Mumbai', 1), ('Mumbai', 1), ('Bangalore', 1)]
   map task 2: [('Chennai', 1), ('Bangalore', 1), ('Hyderabad', 1)]
2. MAP      emitted 12 (key, value) pairs to send over the network
4. SHUFFLE  pairs grouped by key and sent to 2 reducer(s)
   reducer 0 receives: {'Chennai': [1, 1], 'Hyderabad': [1, 1]}
   reducer 1 receives: {'Bangalore': [1, 1, 1, 1, 1], 'Mumbai': [1, 1, 1]}
5. REDUCE   final result:
   Bangalore             5   (from reducer 1)
   Chennai               2   (from reducer 0)
   Hyderabad             2   (from reducer 0)
   Mumbai                3   (from reducer 1)
done in 0.00s
```

Read it top to bottom:
- **13 lines** is the header plus 12 orders. The header is skipped by the mapper, so 12 pairs come out.
- Each map task sees only **its own split**, and knows nothing about the others.
- After the shuffle, **every value for one city is on one reducer**. Reducer 1 got all 5 Bangalore pairs, though they came from 3 different map tasks.
- Each reducer handles several keys, and writes its own part of the result.

### The output folder
On a real cluster the job writes a **folder**, not a file:
```
/foodrun/out/city_count/
├── _SUCCESS          ← empty file: "the job finished"
├── part-00000        ← reducer 0's output (Chennai, Hyderabad)
└── part-00001        ← reducer 1's output (Bangalore, Mumbai)
```
One `part-` file per reducer. (Jobs written with the newer Java API name them `part-r-00000`.) Downstream jobs check for `_SUCCESS` before reading, so they never read a half-written result.

### How many tasks?
- **Mappers = number of input splits.** You don't set it directly. One 1 GB file with 128 MB blocks gives 8 map tasks; FoodRun's 7 small daily files give 7.
- **Reducers = whatever you set** with `mapreduce.job.reduces`. The default is **1**, so by default all the data goes to one machine at the end. Setting it to 0 makes a **map-only job** (good for filtering or converting files: no shuffle at all).

---

## 4. The combiner: shrinking the shuffle

The shuffle is the expensive part. Every pair crosses the network, and is written to disk and sorted on both sides. Fewer pairs means a faster job.

A **combiner** is a reducer that runs **on each mapper's output, before the shuffle**. Map task 1 above emitted `Bangalore 1` twice. A combiner turns that into `Bangalore 2`, one pair instead of two.

Real simulator output on the sample, revenue job with a combiner:
```bash
python3 mapreduce/mapreduce_sim.py data/orders_sample.csv --job revenue --splits 3 --combiner --show
```
```
1. SPLIT    13 lines from 1 file(s) -> 3 splits (map tasks)
   map task 0: [('Bangalore', 1038), ('Chennai', 200), ('Mumbai', 448)]
   map task 1: [('Bangalore', 339), ('Hyderabad', 796), ('Mumbai', 1944)]
   map task 2: [('Chennai', 320)]
2+3. MAP+COMBINE emitted 7 (key, value) pairs to send over the network
4. SHUFFLE  pairs grouped by key and sent to 2 reducer(s)
   reducer 0 receives: {'Chennai': [200, 320], 'Hyderabad': [796]}
   reducer 1 receives: {'Bangalore': [1038, 339], 'Mumbai': [448, 1944]}
5. REDUCE   final result:
   Bangalore         1,377   (from reducer 1)
   Chennai             520   (from reducer 0)
   Hyderabad           796   (from reducer 0)
   Mumbai            2,392   (from reducer 1)
done in 0.00s
```
Each map task now sends **at most one pair per city**.

### At scale: 100,000 orders
The same job on the generated week of data (7 files, 7 map tasks). Real numbers from `run_local.sh`:

| Run | Pairs sent through the shuffle | Result |
|---|---|---|
| No combiner | **92,986** (one per delivered order) | Bangalore 23,768,320 · Chennai 7,004,130 · Hyderabad 11,910,370 · Mumbai 16,643,630 |
| With combiner | **28** (7 map tasks × 4 cities) | Same numbers |

Same answer; 3,300 times fewer pairs to move. On a real cluster this is the difference between moving gigabytes and moving kilobytes. (The simulator's run times, 0.07 s and 0.05 s, don't show the gap, because nothing crosses a real network.)

For Streaming, you pass the reducer as the combiner too: `-combiner "python3 reducer_sum.py"`.

### When is a combiner safe?
Hadoop may run the combiner **zero, one, or many times** on any subset of a mapper's output. So the operation must give the same answer however the values are grouped. It must be **associative** (grouping doesn't matter) and **commutative** (order doesn't matter).

| Operation | Combiner safe? | Why |
|---|---|---|
| Sum, count | ✅ | 1+1+1 = (1+1)+1 |
| Max, min | ✅ | max(max(a,b),c) = max(a,b,c) |
| **Average** | ❌ as is | avg(avg(10,20), 30) = 22.5, but avg(10,20,30) = 20 |
| Average, done right | ✅ | Emit `(sum, count)` pairs, add both in the combiner, divide only in the final reducer |
| Count distinct | ❌ as is | Counts from two mappers can include the same customer |
| Median | ❌ | Needs all the values together |

---

## 5. The partitioner, and skew

**Which reducer gets which key?** The **partitioner** decides. The default, **HashPartitioner**, does:
```
reducer number = hash(key) mod number_of_reducers
```
So every `Bangalore` pair from every mapper lands on the same reducer, which is the whole point. In the simulator, `hash` of Bangalore and Mumbai gave reducer 1; Chennai and Hyderabad gave reducer 0.

### Skew: when one key is too big
Look at the generated data: Bangalore has **40,013** orders and Chennai **11,959**. The reducer that gets Bangalore does over 3 times the work, and the job isn't finished until the slowest reducer is.

Now imagine a key like `city = NULL` holding half the data, or one huge restaurant chain. One reducer runs for an hour while 99 sit idle. This is **data skew**, one of the most common performance problems in all of big data, and it comes back in Spark (Chapter 11).

Fixes:
- **A combiner** shrinks the hot key's data before the shuffle (works for sums and counts).
- **Salting**: add a random suffix to the hot key (`Bangalore_1`, `Bangalore_2`, …) so it spreads over several reducers, then add up the pieces in a second step.
- **A custom partitioner** that gives the hot key its own reducers.
- **Filter junk keys** such as NULLs early, in the map step.

---

## 6. Hadoop Streaming: running your Python scripts on a cluster

MapReduce jobs are normally written in Java. **Hadoop Streaming** lets any program that reads stdin and writes stdout act as a mapper or reducer. Your scripts already follow that rule.

> **Read-along.** This repo has no Hadoop cluster. The command is the standard Hadoop 3 Streaming command; `run_local.sh` runs the same scripts with `cat | sort` instead.

```bash
# 1. Put the data in HDFS (lesson 5)
hdfs dfs -mkdir -p /foodrun/raw
hdfs dfs -put data/generated/order_date=* /foodrun/raw/

# 2. Run the job
hadoop jar $HADOOP_HOME/share/hadoop/tools/lib/hadoop-streaming-*.jar \
  -D mapreduce.job.reduces=2 \
  -files mapper_city_count.py,reducer_sum.py \
  -mapper   "python3 mapper_city_count.py" \
  -combiner "python3 reducer_sum.py" \
  -reducer  "python3 reducer_sum.py" \
  -input  '/foodrun/raw/order_date=*' \
  -output /foodrun/out/city_count

# 3. Read the result
hdfs dfs -ls  /foodrun/out/city_count
hdfs dfs -cat /foodrun/out/city_count/part-*
```

| Part | Meaning |
|---|---|
| `-D ...`, `-files ...` | **Generic options. They must come first**, before `-mapper` and the rest |
| `-D mapreduce.job.reduces=2` | Use 2 reducers |
| `-files` | Ship these scripts to every machine that runs a task |
| `-input '/foodrun/raw/order_date=*'` | A glob: one entry per day folder. Streaming reads the files inside the folders it is given, but not folders inside those, so point it at the day folders |
| `-output` | **Must not exist yet.** Hadoop refuses to overwrite, so you never lose an old result by accident. Delete it first with `hdfs dfs -rm -r` when re-running |

With the week of data, the result files together hold the same 4 lines as `results/city_count.tsv`: Bangalore 40013, Chennai 11959, Hyderabad 19982, Mumbai 28046.

> **Go deeper: what a Java job looks like.** A Java MapReduce job has a `Mapper` class with a `map()` method, a `Reducer` class with a `reduce()` method, and a driver `main()` that sets the input path, output path, key and value types, and number of reducers. The classic WordCount example is about 60 lines. The Python version above is about 25, which is one reason Streaming was popular, and the reason Hive (lesson 9) was invented: to avoid writing either.

---

## 7. Failures and slow machines

MapReduce assumes machines fail (lesson 3):
- **A task fails** (crash, bad disk): it is **retried on another machine**, up to **4 attempts** by default (`mapreduce.map.maxattempts`, `mapreduce.reduce.maxattempts`). After that, the whole job fails.
- **A whole machine dies**: its running tasks are rerun elsewhere. Even its *finished* map tasks may be rerun, because their output was on that machine's local disk and the reducers can no longer fetch it.
- **A machine is just slow** (a "straggler"): with **speculative execution**, Hadoop starts a second copy of the slow task on another machine, uses whichever copy finishes first, and kills the other.

This works because map and reduce tasks have **no side effects**: running one twice gives the same output. Write your mappers that way. A mapper that also sends an email or inserts into a database will do it twice.

---

## 8. Why MapReduce is slow

MapReduce was a breakthrough in 2004. It is rarely used directly today. The reasons:

1. **Disk everywhere.** Map output is spilled to local disk, then fetched, then merged; reduce output goes to HDFS, written 3 times.
2. **Chained jobs go through HDFS.** A real question like "top 3 restaurants by revenue per city" needs several MapReduce jobs in a row. Each job writes its full result to HDFS and the next job reads it back.
3. **Start-up cost.** Each job starts fresh processes for every task, which costs seconds before any data is read.
4. **Only map and reduce.** Joins, sorting, and multi-step logic have to be squeezed into that shape by hand.
5. **Batch only.** Nothing is interactive. A simple query takes minutes.

```
MapReduce:  job 1 → HDFS → job 2 → HDFS → job 3 → HDFS
Spark:      step 1 → memory → step 2 → memory → step 3 → write once
```

Lesson 8 shows how Spark fixed this. The model itself lives on: Spark still has a map side, a **shuffle**, and a reduce side. When a Spark job is slow in Chapter 11, the cause is usually the shuffle you just learned about.

---

## Common mistakes
1. **Using a combiner for an average.** Emit `(sum, count)` instead, and divide only at the end.
2. **Assuming the reducer sees all the data.** Each reducer sees only the keys its partition gave it. With 2 reducers you get 2 output files.
3. **Forgetting that the input to a reducer is sorted, and depending on order *within* a key.** Values for one key arrive in no guaranteed order.
4. **Re-running into an existing output folder.** The job fails with "output directory already exists". Delete it first, on purpose.
5. **Leaving the default of 1 reducer on a big job.** All the data funnels into one machine.
6. **Side effects in a mapper.** Retries and speculative execution can run it twice.

## Interview questions
1. Explain MapReduce with an example. Which parts does the programmer write, and which does the framework do?
2. What happens in the shuffle and sort phase? Why is it expensive?
3. What is a combiner? When can you not use one? How do you compute an average with one?
4. How does Hadoop decide how many mappers and reducers to run?
5. What is data skew in MapReduce, and how do you deal with it?
6. What is speculative execution?
7. Why did Spark replace MapReduce for most workloads?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#06-mapreduce))
1. Write the map and reduce logic, in words or Python, for **orders per payment method** (CARD, CASH, UPI). Can the reducer be used as a combiner?
2. You want the **average order value per city**. Explain why `reducer_sum.py` with a "divide at the end" step cannot simply be reused as a combiner, and design map, combine and reduce steps that are correct.
3. A job reads 20 files of 300 MB each with a 128 MB block size, and `mapreduce.job.reduces=5`. How many map tasks run? How many output files are written, and what are they called?
4. In the 100,000-order run, the no-combiner job sent 92,986 pairs. Why exactly 92,986? And why exactly 28 with the combiner?
5. Run `python3 mapreduce/mapreduce_sim.py data/orders_sample.csv --job count --splits 2 --reducers 3 --show`. Which cities share a reducer now? Does the final answer change?

**Next:** [07-yarn.md](07-yarn.md)

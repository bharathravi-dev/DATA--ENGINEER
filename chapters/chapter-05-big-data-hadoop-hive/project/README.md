# FoodRun Orders: Chapter 5 Mini Project

This is the code for [lesson 14](../14-mini-project-foodrun-orders.md). Read the lesson first, because it explains each step. This page only tells you how to run things and what you should see.

FoodRun is a made-up food-delivery app used throughout these notes.

**What you'll do:**
1. Generate a week of fake FoodRun orders, one folder per day.
2. Count orders and revenue per city with a Python mapper and reducer: MapReduce on your laptop, no Hadoop needed.
3. Load the same files into Hive (in Docker) and answer business questions with HiveQL.

---

## Quick start

```bash
cd chapters/chapter-05-big-data-hadoop-hive/project

# Parts 1–2: generate data + MapReduce. Needs only Python 3.
./run_local.sh

# Parts 3–5: Hive. Needs Docker. Run run_local.sh first.
./run_hive_docker.sh
```

If a script says "permission denied", run `chmod +x run_local.sh run_hive_docker.sh` once.

---

## What's in this folder

```
project/
├── data/
│   ├── orders_sample.csv        12 orders with a header row, for checking the scripts by eye
│   └── generated/               made by generate_orders.py; git ignores it
│       └── order_date=2026-03-01/orders.csv  … one folder per day
├── generate_orders.py           makes the fake orders (same arguments → same files)
├── mapreduce/
│   ├── mapper_city_count.py     one order line in → "city<TAB>1" out
│   ├── mapper_city_revenue.py   "city<TAB>amount" out, DELIVERED orders only
│   ├── reducer_sum.py           adds up the values for each city
│   └── mapreduce_sim.py         shows the split → map → combine → shuffle → reduce phases
├── hive/
│   ├── 00_hiveql_basics.hql     lesson 10 warm-up on the 12-order sample
│   ├── 01_create_tables.hql     external CSV table, managed ORC table, bucketed table, Parquet copy
│   ├── 02_queries.hql           business questions Q1–Q8
│   └── 03_acid_optional.hql     UPDATE / DELETE demo; may fail, and that's fine
├── results/                     outputs land here; the 100,000-order run is committed
├── run_local.sh                 runs Parts 1–2
└── run_hive_docker.sh           runs Parts 3–5
```

The columns in every CSV file are:

```
order_id,order_date,order_time,city,restaurant_id,restaurant_name,cuisine,customer_id,status,payment_method,total_amount
```

---

## `run_local.sh`: generate data and run MapReduce

```bash
./run_local.sh            # 100,000 orders (the numbers in the notes use this)
./run_local.sh 1000000    # 1 million orders; du -sh shows about 72M
```

What it does:

| Step | What happens | Output |
|---|---|---|
| 1 | Runs the count mapper and reducer on the 12-order sample | Printed. Expected: Bangalore 5, Chennai 2, Hyderabad 2, Mumbai 3 |
| 2 | Deletes `data/generated/` and generates fresh orders for 7 days | `data/generated/order_date=…/orders.csv` |
| 3 | Orders per city: `cat \| mapper \| sort \| reducer` | `results/city_count.tsv` |
| 4 | Delivered revenue per city, the same way | `results/city_revenue.tsv` |
| 5 | The revenue job again in the simulator: first without a combiner, then with one | Printed |

> ⚠️ **After a 1-million run, run `./run_local.sh` again with no number.** Step 2 replaces `data/generated/` every time, and the expected numbers below (and in the Hive part) are for 100,000 orders.

### Expected results (100,000 orders)

The generator uses a fixed random seed, so you should get exactly these numbers.

| City | Orders (`city_count.tsv`) | Delivered revenue (`city_revenue.tsv`) |
|---|---:|---:|
| Bangalore | 40,013 | 23,768,320 |
| Chennai | 11,959 | 7,004,130 |
| Hyderabad | 19,982 | 11,910,370 |
| Mumbai | 28,046 | 16,643,630 |
| **Total** | **100,000** | **59,326,450** |

Other numbers you can check:
- 92,986 delivered orders and 7,014 cancelled
- Payment methods: UPI 59,794, CARD 25,162, CASH 15,044
- 19,865 different customers
- The seven daily files add up to 7,494,592 bytes (about 7.5 MB)

**The combiner (Step 5):** without it, all 92,986 `(city, amount)` pairs go through the shuffle. With it, each of the 7 map tasks adds up its own pairs first and sends only one pair per city: 7 × 4 = **28 pairs**. The final totals are the same. That's the whole point of a combiner.

---

## Running the scripts by hand

`generate_orders.py` and `mapreduce_sim.py` print their options with `--help`.

**`generate_orders.py`**

| Option | Default | Meaning |
|---|---|---|
| `--orders` | 100000 | Total number of orders |
| `--days` | 7 | Number of days, one folder each |
| `--start` | 2026-03-01 | First day, `YYYY-MM-DD` |
| `--out` | `data/generated` | Where to write the folders |

**`mapreduce/mapreduce_sim.py`**

| Option | Default | Meaning |
|---|---|---|
| `input` | (required) | One CSV file, or a folder of CSV files |
| `--job` | `count` | `count` = orders per city, `revenue` = delivered revenue per city |
| `--splits` | 4 | How many input pieces, which is the number of map tasks |
| `--reducers` | 2 | How many reduce tasks |
| `--combiner` | off | Add up inside each map task before the shuffle |
| `--show` | off | Print every pair. Use it only on the small sample |

Try it on the sample to watch every pair move:

```bash
python3 mapreduce/mapreduce_sim.py data/orders_sample.csv --job count --show
```

The plain pipeline, without the simulator:

```bash
cat data/orders_sample.csv | python3 mapreduce/mapper_city_count.py | sort | python3 mapreduce/reducer_sum.py
```

---

## `run_hive_docker.sh`: Hive in Docker

> **Tested end to end on apache/hive:4.0.0 (2026-12-13).** All four `.hql` files ran, and the Hive results matched the numbers in lessons 10 and 14 (those were first worked out with Python on the same data). The output is saved to `results/hive_output.txt`, and the output from that test run is committed so you can compare it with your own run. If something fails, start with the notes at the top of the script.

**You need:** Docker, about 1–2 GB of free memory, an internet connection the first time (to download the image), and `data/generated/` from `run_local.sh`.

```bash
./run_hive_docker.sh          # start Hive, load the data, run 00–03, then remove the container
./run_hive_docker.sh --keep   # the same, but leave the container running so you can explore
```

What it does:
1. Starts the `apache/hive:4.0.0` image as a container named `hive4`, running HiveServer2 on ports 10000 and 10002.
2. Waits up to 3 minutes for Beeline (Hive's command-line client) to connect.
3. Copies the generated data, the sample and the `.hql` files into `/tmp/foodrun/` inside the container.
4. Runs `00` → `03` with `beeline -f` and saves everything to `results/hive_output.txt`. If `03_acid_optional.hql` fails, the script carries on.

With `--keep`, open a Hive prompt with:

```bash
docker exec -it hive4 beeline -u 'jdbc:hive2://localhost:10000/'
```

When you're done, remove the container:

```bash
docker rm -f hive4
```

**If Docker isn't an option:** read the `.hql` files next to lesson 14 and compare them with the Python numbers above. You'll run the same kind of SQL on Databricks in Chapter 6.

---

## Git and generated files

`.gitignore` keeps `data/generated/` out of git. You can rebuild it at any time with `./run_local.sh`, and the 1-million-order data is too big to commit.

`results/` **is** committed. It holds the output of the 100,000-order run (`city_count.tsv`, `city_revenue.tsv`) and the Hive test run (`hive_output.txt`), so you can check your numbers without running anything. Running the scripts again overwrites these files. If you ran with 1 million orders, `git diff` will show changed numbers; `git checkout -- results/` puts the committed copies back.

---

**Back to the lesson:** [14: Mini project: FoodRun orders](../14-mini-project-foodrun-orders.md) · **Chapter home:** [Chapter 5 README](../README.md)

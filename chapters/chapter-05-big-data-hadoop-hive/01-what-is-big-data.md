# 01: What Is Big Data?

> "Big data" is not a number of gigabytes. It is data that has become **too big, too fast or too messy for one computer and one ordinary database to handle well**. This lesson follows FoodRun, our made-up food-delivery app, from 12 orders to billions, and names each problem it meets along the way.

## What you'll learn
- When data becomes "big": the moment one computer is not enough
- The **5 Vs**: Volume, Velocity, Variety, Veracity, Value
- Why companies keep data they cannot use yet
- The words *structured*, *semi-structured* and *unstructured*

---

## 1. FoodRun grows up

In Chapter 1, FoodRun had **6 restaurants and 12 orders**. The whole database fits in a few kilobytes, and any laptop answers any question about it instantly.

Now imagine FoodRun becomes popular.

| Year | Orders per day | Data per day | Where it lives | What goes wrong |
|---|---|---|---|---|
| 1 | 500 | ~50 KB | One PostgreSQL database | Nothing |
| 2 | 50,000 | ~5 MB | Same database, bigger server | Monthly reports take minutes |
| 3 | 2 million | ~200 MB orders, plus 20 GB of app click logs | Database for orders; logs in files | Reports take hours, and the click logs don't fit in the database at all |
| 5 | 20 million | ~2 GB orders, ~200 GB logs, GPS pings, photos | ??? | One machine can no longer store or process a year of it |

> The sizes are rough, for teaching. A real order row is about 100 bytes; a click-log line is a few hundred bytes.

Somewhere between Year 2 and Year 5, FoodRun crosses a line. **Buying a bigger computer stops being enough.** That line is where "big data" begins.

Three things grew, not one:
1. **How much** data there is (2 GB → 200 GB a day).
2. **How fast** it arrives (a few orders a minute → thousands a second).
3. **How many kinds** there are (neat order rows → logs, GPS pings, photos, reviews).

The 5 Vs give names to exactly these problems, and add two more.

---

## 2. The 5 Vs

The first three Vs come from a 2001 note by analyst Doug Laney. Veracity and Value were added later by others, which is why you will sometimes see "3 Vs", "4 Vs" or even "7 Vs". The **5 Vs** below are the version most courses and interviews use.

### Volume: how much
The plain amount of data. A single 20 TB disk is big, but at Year 5 FoodRun produces about 70 TB a year of logs alone, and it wants to keep several years.

**The problem it causes:** the data no longer fits on one machine's disks, and reading it all takes too long. One disk reads roughly 100–200 MB per second, so reading 70 TB from one disk takes **about 4–8 days**. Split it over 1,000 disks reading at the same time and it takes minutes. That one sum is the whole reason Hadoop exists.

### Velocity: how fast
How quickly new data arrives, and how quickly you need answers.

- Batch: "Give me yesterday's revenue by 9 am." Speed matters, but hours are fine.
- Real time: "This delivery rider has stopped moving for 10 minutes. Alert support **now**." Seconds matter.

**The problem it causes:** writing thousands of events a second into one database, and answering questions while the data is still arriving. Hadoop handles batch. Streaming tools (Kafka, Spark Structured Streaming, Chapters 13–14) handle the real-time side.

### Variety: how many kinds
| Kind | What it means | FoodRun example |
|---|---|---|
| **Structured** | Rows and columns with a fixed schema | The `orders` table: `order_id`, `total_amount`, `status` |
| **Semi-structured** | Has some structure (keys, tags) but rows can differ | App events as JSON: `{"event":"add_to_cart","item":"Masala Dosa","coupon":"FIRST50"}`; some events have a coupon, some don't |
| **Unstructured** | No schema at all | Food photos, voice notes to support, free-text reviews |

**The problem it causes:** a relational database wants a schema before you store anything. With JSON that changes every app release, photos and text, you want to **store first and decide the structure later**. This idea is called *schema-on-read*, and Hive is built on it (lesson 9).

### Veracity: how trustworthy
Is the data correct? Real data is dirty:
- A rider's GPS jumps 40 km in one second.
- The same order arrives twice because the app retried.
- A restaurant's city is typed "Bengaluru" in one row and "Bangalore" in another.
- Some events are missing a timestamp.

**The problem it causes:** wrong numbers. At big data scale you cannot fix rows by hand, so cleaning must be automated. Chapter 20 (data quality) is about this.

### Value: is it worth it?
Storing and processing data costs money. Data only matters if it leads to a better decision or product:
- Click logs → "users who see delivery time first order 8% more" → change the app.
- GPS pings → better delivery time estimates → fewer cancellations.

**The problem it causes:** it is easy to collect everything and learn nothing. A data engineer's job is to make the valuable data easy and cheap to use.

### The 5 Vs on one page
```
            VOLUME                VELOCITY              VARIETY
        "too much to store"   "arrives too fast"    "too many shapes"
               │                     │                     │
               └──────────┬──────────┴──────────┬──────────┘
                          ▼                     ▼
                     VERACITY                 VALUE
                "can we trust it?"     "is it worth the cost?"
```
Volume, Velocity and Variety describe **the data**. Veracity and Value describe **whether it is useful**.

---

## 3. Why keep data you can't use yet?

Before about 2005, companies usually threw away raw logs after a few days. Storage was expensive, and the only way to analyse data was to load it into a costly database, so only cleaned, summarised data was kept.

Two things changed that:
1. **Disks got very cheap.** Storing a terabyte on ordinary hard disks became affordable for any company.
2. **New tools could process raw files directly**, without loading them into a database first. Hadoop was the first popular one.

So the new habit became **"keep everything raw, and work out the questions later."** This is the idea behind the *data lake* that you met in [Chapter 4, lesson 3](../chapter-04-data-modeling/03-warehouse-lake-lakehouse.md). The risk is a *data swamp*: lots of raw files that nobody understands. Catalogs like the Hive metastore (lesson 9) exist to stop that.

---

## 4. So what counts as big data?

There is no official size. A practical test:

| Question | If "yes", you may need big data tools |
|---|---|
| Does the data fit on one machine's disk with room to spare? | No → Volume |
| Can one machine process it in the time you need? | No → Volume and Velocity |
| Can you define the schema before you store it? | No → Variety |

Plenty of companies call 50 GB "big data". It isn't: a laptop with DuckDB or PostgreSQL handles 50 GB easily. **Use the simplest tool that works.** Distributed tools add cost and complexity, and they only pay off once one machine really cannot do the job.

> **Go deeper:** single machines have grown a lot since Hadoop began (a laptop can now have 64 GB of RAM, and a cloud server several terabytes). Many workloads that needed a cluster in 2010 now run on one large machine. This "do you even need a cluster?" question comes up in system design interviews.

---

## Common mistakes
1. Defining big data only by size. Speed and variety matter as much.
2. Reaching for a cluster when the data fits on one machine. It is slower to build and costs more to run.
3. Keeping everything with no catalog or ownership, which turns a data lake into a swamp.
4. Ignoring veracity. Bigger dirty data just gives you wrong answers faster.

## Interview questions
1. What is big data? Explain the 5 Vs with an example.
2. What are structured, semi-structured and unstructured data? Give an example of each.
3. Why did companies start keeping raw data instead of throwing it away?
4. When would you **not** use big data tools?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#01-what-is-big-data))
1. For a ride-hailing app, give one example of each of the 5 Vs.
2. Classify as structured, semi-structured or unstructured: (a) a CSV of payments, (b) a restaurant menu as JSON, (c) a scanned invoice PDF, (d) web server log lines like `2026-03-01 10:02:03 GET /menu/4 200`.
3. One disk reads 150 MB/s. How long does it take to read 3 TB from one disk? From 100 disks at once? (Show the sums.)

**Next:** [02-scaling-up-vs-out.md](02-scaling-up-vs-out.md)

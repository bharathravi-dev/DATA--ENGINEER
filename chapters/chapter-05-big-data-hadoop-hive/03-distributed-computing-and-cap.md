# 03: Distributed Computing and the CAP Theorem ⭐

> Lesson 2 ended with a choice: use many ordinary machines instead of one big one. This lesson covers what changes when you do. The six ideas here (cluster, parallelism, partitioning, data locality, replication and fault tolerance) show up in every tool from Hadoop to Spark to Kafka. The CAP theorem then explains a trade-off that every distributed database has to make.

## What you'll learn
- The words **cluster**, **node**, **master** and **worker**
- **Parallelism**: splitting one job into many tasks
- **Data locality**: why you move the code to the data
- **Replication** and **fault tolerance**
- The **CAP theorem** in plain words, with FoodRun examples

---

## 1. Cluster, node, master, worker

| Word | Meaning | FoodRun picture |
|---|---|---|
| **Node** | One computer in the group | One server in FoodRun's data centre |
| **Cluster** | A group of nodes connected by a network that work as one system | 100 servers that together store and process all orders |
| **Master** (or *coordinator*, *driver*) | The node that decides who does what and keeps track of progress | The manager handing out work |
| **Worker** | A node that does the actual work: stores data and runs tasks | The staff doing the counting |
| **Rack** | A cabinet of servers that share one network switch and power supply | Servers 1–20 sit in rack A, 21–40 in rack B, and so on |

```
                    ┌───────────────┐
                    │    MASTER     │  knows where data is,
                    │ (coordinator) │  hands out tasks
                    └───────┬───────┘
          ┌─────────────────┼─────────────────┐
          ▼                 ▼                 ▼
     ┌─────────┐       ┌─────────┐       ┌─────────┐
     │ WORKER 1│       │ WORKER 2│       │ WORKER 3│   each stores part of
     │ disk+CPU│       │ disk+CPU│       │ disk+CPU│   the data and runs tasks
     └─────────┘       └─────────┘       └─────────┘
```

Almost every tool in this course has this shape:

| Tool | Master | Workers |
|---|---|---|
| HDFS (storage) | NameNode | DataNodes |
| YARN (resources) | ResourceManager | NodeManagers |
| Spark | Driver | Executors |
| Kafka (Ch 13) | Controller | Brokers |

---

## 2. Parallelism: split the job into tasks

**Question:** how many orders did each city get last year? Say there are 7 billion orders.

**One machine:** read all 7 billion rows, one after another.

**A cluster of 100 workers:**
1. Split the data into many pieces (*partitions*, or *blocks* in HDFS).
2. Each worker counts its own pieces **at the same time** as the others. This is *parallelism*.
3. Combine the partial counts into the final answer.

```
 7 billion orders
 ┌──────┬──────┬──────┬─── ... ───┬──────┐
 │ part │ part │ part │           │ part │     split
 └──┬───┴──┬───┴──┬───┴─── ... ───┴──┬───┘
    ▼      ▼      ▼                  ▼
  count  count  count     ...      count        in parallel, one task per part
    │      │      │                  │
    └──────┴──────┴──────┬───────────┘
                         ▼
               add up the partial counts        combine
          Bangalore 2.8B, Mumbai 1.96B, ...
```

This "split, work in parallel, combine" pattern is exactly what MapReduce does (lesson 6), and Spark does it too.

### Two words you will hear a lot
- **Embarrassingly parallel:** the pieces need nothing from each other. Counting rows per piece is like this. These jobs speed up almost perfectly as you add machines.
- **Shuffle:** moving data between machines so that all rows with the same key (say, all Mumbai rows) end up on the same machine. Shuffles go over the network, so they are the slow, expensive part of most jobs. You will meet them again in MapReduce, Hive and Spark.

---

## 3. Data locality: move the code, not the data

Data is big; code is small. A counting program is a few kilobytes. A block of data is 128 MB.

So instead of sending data across the network to wherever the program is, the cluster **sends the program to the machine that already holds the data**. This is **data locality**.

```
BAD: move the data                      GOOD: move the code
 ┌─────────┐   128 MB over network       ┌─────────┐
 │ worker  │ ─────────────────────►      │ worker  │ ◄── 5 KB program
 │ (data)  │                 [program]   │ (data + │
 └─────────┘                             │ program)│
                                         └─────────┘
```

Order of preference when Hadoop schedules a task:
1. **Node-local:** the task runs on the node that holds the block. No network.
2. **Rack-local:** another node in the same rack. Only the rack's own switch is used.
3. **Off-rack:** a node in a different rack. Slowest.

> **Go deeper:** in the cloud, storage (Amazon S3, Azure Data Lake Storage) is usually separate from compute, so pure data locality is gone. Fast networks, columnar file formats and caching make up for it. This *separation of storage and compute* is the big change after Hadoop (lesson 4).

---

## 4. Replication and fault tolerance

With hundreds of cheap machines, failures are normal (lesson 2). Two ideas keep the system running:

### Replication: keep copies
Store each piece of data on **several** machines. HDFS keeps **3 copies** of every block by default, and puts them on different racks so that even losing a whole rack loses no data.

```
block 7 of orders.csv
    copy 1 → worker 4  (rack A)
    copy 2 → worker 23 (rack B)
    copy 3 → worker 27 (rack B)
```
If worker 4 dies, block 7 can still be read from worker 23 or 27, and the system makes a new third copy somewhere else.

### Fault tolerance: re-run failed work
**Fault tolerance** means the system keeps working, and gives the right answer, when parts of it fail.
- Jobs are split into small tasks, so a failed task is just **run again** on another node. You lose minutes, not the whole job.
- The master watches workers through **heartbeats**: small "I'm alive" messages sent every few seconds. No heartbeat for long enough, and the worker is marked dead.

### The cost of replication
- 3 copies means **3× the disk space**: 1 TB of orders uses 3 TB of disk.
- Writes are slower, because every block is written three times.
- When copies can be updated, they can **disagree**. That leads to CAP.

---

## 5. The CAP theorem

The CAP theorem is about distributed systems that **store data in more than one place** and let you read and write it. Eric Brewer stated it as a conjecture in 2000; Seth Gilbert and Nancy Lynch proved it in 2002.

### The three letters
| Letter | Name | Plain meaning |
|---|---|---|
| **C** | Consistency | Every read sees the **latest** write. All copies look the same. |
| **A** | Availability | Every request gets an answer (not an error), even if some nodes are down. |
| **P** | Partition tolerance | The system keeps working when the network **splits**, so some nodes cannot talk to others. |

A **network partition** here means a network failure, not a table partition. For example, the link between FoodRun's Mumbai and Bangalore data centres goes down, and both halves are still running but can't talk to each other.

### The theorem in one sentence
> **When the network splits, you must choose: stay consistent (refuse some requests) or stay available (accept that some answers may be out of date).**

You cannot avoid network splits in a real distributed system, so P is not optional. The real choice is **C or A during a split**. That is why people say "CP" or "AP".

### A FoodRun story
FoodRun keeps a customer's wallet balance (₹500) in two data centres. The link between them breaks. Anil, connected to Mumbai, pays ₹400 for an order. A moment later, through Bangalore, he tries to pay ₹300 for another.

| Choice | What happens | Good for |
|---|---|---|
| **CP**: consistency first | Bangalore can't confirm the latest balance with Mumbai, so it **refuses** the payment ("try again later"). No money is double-spent, but the service is partly unavailable. | Wallets, payments, stock levels, bookings |
| **AP**: availability first | Bangalore still sees ₹500 and **accepts** the payment. Both payments go through; the balance is now wrong (−₹200) and must be fixed later. | Likes, view counts, restaurant ratings, a shopping cart, a "recently viewed" list |

### Where tools sit (roughly)
| System | Usually | Note |
|---|---|---|
| HDFS NameNode | CP | One active NameNode decides; if it can't be reached, writes stop |
| HBase, ZooKeeper | CP | |
| Cassandra, DynamoDB | AP by default | You can tune them towards consistency per query |
| A single PostgreSQL server | Not really a CAP question | No network split inside one machine. CAP applies once you replicate |

> These labels are simplifications. Many databases let you tune the trade-off. Interviewers want to see that you understand the **trade-off**, not memorised labels.

### Eventual consistency
AP systems usually promise **eventual consistency**: if writes stop, all copies will **eventually** agree. "Eventually" is often milliseconds, but during a split it can be longer.

> **Go deeper:** **PACELC** extends CAP: *if there is a Partition, choose A or C; Else (normal operation), choose Latency or Consistency.* Even without failures, waiting for all copies to confirm a write makes it slower. *Designing Data-Intensive Applications* (Kleppmann), Chapter 9, explains why CAP is a narrow theorem and how real systems are described more precisely.

---

## 6. How this chapter uses these ideas

| Idea | Where you'll see it |
|---|---|
| Master/worker | HDFS NameNode/DataNode (5), YARN ResourceManager/NodeManager (7), HiveServer2 + metastore (9) |
| Split into blocks/partitions | HDFS blocks (5), MapReduce input splits (6), Hive partitions and buckets (12) |
| Parallel tasks + shuffle | Map tasks, shuffle and reduce tasks (6) |
| Data locality | MapReduce runs map tasks where the blocks are (6) |
| Replication | HDFS keeps 3 copies (5) |
| Fault tolerance | Failed map/reduce tasks are re-run (6); NameNode high availability (5) |
| CAP | Why HDFS has one active NameNode (5); the NoSQL databases in Ch 1 |

---

## Common mistakes
1. Thinking "partition" in CAP means a table partition. It means a **network** split.
2. Saying "pick any two of C, A, P". In a distributed system you can't give up P; you choose C or A **when a split happens**.
3. Forgetting that shuffles cost network time. Most slow distributed jobs are slow because of the shuffle.
4. Forgetting that 3× replication means 3× the disk.
5. Assuming data locality still applies in the cloud. Storage and compute are usually separate there.

## Interview questions
1. What is data locality, and why does it matter?
2. Explain replication and fault tolerance. How does a distributed system survive a node failure?
3. Explain the CAP theorem with an example. Why is P not really optional?
4. What is eventual consistency? Give a use case where it is fine and one where it isn't.
5. What is a shuffle, and why is it expensive?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#03-distributed-computing-and-cap))
1. A cluster stores 40 TB of data with replication factor 3. How much raw disk does it use? If each node has 12 TB of disk, what is the minimum number of nodes, before leaving any free space?
2. For each, CP or AP, and why: (a) a seat booking system for buses, (b) a counter of how many people viewed a restaurant page, (c) a rider's live location shown to the customer.
3. In the "count orders per city" job, which step needs a shuffle and which does not?

**Next:** [04-history-rdbms-to-lakehouse.md](04-history-rdbms-to-lakehouse.md)

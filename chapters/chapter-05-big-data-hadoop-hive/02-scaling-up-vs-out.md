# 02: Scaling Up vs Scaling Out

> When one computer is too small there are only two choices: buy a **bigger computer**, or use **more computers**. Almost every big data tool you will learn is built for the second choice. This lesson explains why.

## What you'll learn
- **Vertical scaling** (scale up) and **horizontal scaling** (scale out)
- The limits and costs of each
- What "commodity hardware" means and why Google bet on it
- Which FoodRun systems should scale which way

---

## 1. Two ways to grow

Think of FoodRun's kitchen. Orders are piling up. You can:

- **Scale up:** replace the cook with a faster cook and a bigger stove. Still one kitchen.
- **Scale out:** open more kitchens, each with an ordinary cook, and share the orders between them.

Computers work the same way.

```
SCALE UP (vertical)                  SCALE OUT (horizontal)

  ┌──────────────┐                   ┌────┐ ┌────┐ ┌────┐ ┌────┐
  │              │                   │ PC │ │ PC │ │ PC │ │ PC │  ... add more
  │   ONE  BIG   │                   └────┘ └────┘ └────┘ └────┘
  │   SERVER     │                      ▲      ▲      ▲      ▲
  │  more CPU,   │                      └──────┴──┬───┴──────┘
  │  RAM, disk   │                           network
  └──────────────┘                    (work is split between them)
```

| | Scale up (vertical) | Scale out (horizontal) |
|---|---|---|
| What you do | Add CPU, RAM or disk to **one** machine | Add **more machines** and split the work |
| Code changes | None: the same program runs, just faster | The software must know how to split work across machines |
| Limit | The biggest machine you can buy | Very high: add machines as you need them |
| Cost curve | Gets expensive fast: top-end servers cost far more per unit of power | Roughly linear: 10 machines cost about 10× one machine |
| If it breaks | Everything stops (a *single point of failure*) | One machine fails, the rest carry on |
| Examples | A bigger PostgreSQL server | Hadoop, Spark, Cassandra, Kafka, Snowflake |

---

## 2. Why scale up hits a wall

Scaling up is the right first step. It is simple: no code changes, no new tools. FoodRun's Year 2 fix (a bigger database server) was correct.

But it has three hard limits:

1. **There is a biggest machine.** You cannot buy a server with 10,000 CPU cores and a petabyte of RAM.
2. **Price grows faster than power.** Going from a normal server to a top-end one can cost many times more for maybe twice the power.
3. **It is still one machine.** When it fails, or needs a reboot for an update, the system is down.

And the disk-speed sum from lesson 1 still applies: one machine has a limited number of disks, and **reading data from disk is usually the slowest step**. More CPU does not make a disk read faster.

---

## 3. Commodity hardware: Google's bet

**Commodity hardware** means ordinary, cheap servers built from standard parts, the opposite of a specialised, expensive "big iron" machine.

In the early 2000s Google had to store and index the whole web. Instead of buying the biggest servers available, it built its systems on thousands of cheap machines and **wrote software that expected them to fail**.

That last part is the key idea. With 1,000 cheap machines, something breaks **every day**: a disk, a power supply, a network cable. So:
- Data is **copied** to several machines (*replication*). Lose one, read another.
- Work is split into **small tasks**. If a machine dies, only its tasks are re-run elsewhere.
- The software, not the hardware, provides reliability.

Hadoop copied this design (lesson 4 tells the story). HDFS keeps three copies of every block (lesson 5). MapReduce re-runs failed tasks (lesson 6).

---

## 4. The cost of scaling out

Scaling out is not free. You now have a **distributed system**, and distributed systems are hard:

| New problem | FoodRun example |
|---|---|
| **The network is slow** compared with local memory and disk | Adding up revenue needs numbers from 100 machines; moving them is the slow part |
| **Machines fail mid-job** | Machine 37 dies while counting Tuesday's orders |
| **Coordination** | Which machine counts which orders? Who adds up the final total? |
| **Consistency** | Two copies of a customer record disagree after a network glitch |
| **Operations** | 100 machines to patch, monitor and pay for |

Lesson 3 looks at these problems properly. The tools in this chapter (HDFS, MapReduce, YARN) exist to hide them, so you can write "count orders per city" and let the system worry about the 100 machines.

> **Rule of thumb:** scale up until it hurts, then scale out. A single well-tuned database server handles more than most people expect.

---

## 5. Which way does each FoodRun system scale?

| System | Best choice | Why |
|---|---|---|
| Order-taking database (OLTP) | Scale up first; add read replicas | Needs strong consistency and fast single-row writes. Splitting it over many machines (*sharding*) is possible but complex |
| Analytics on years of orders and logs | Scale out | Huge scans that split naturally: each machine reads its own part |
| Click-event stream | Scale out | Thousands of events a second; Kafka spreads them over many machines |
| A daily 2 GB report | Scale up (or one machine) | Fits easily on one machine; a cluster is overkill |

> **Go deeper:** cloud platforms blur the line. With Snowflake or Databricks you "scale up" by picking a bigger warehouse or cluster size and "scale out" by adding clusters, all from a menu. Underneath, it is still many machines working together (Chapters 6 and 17).

---

## Common mistakes
1. Building a cluster before trying a bigger single machine.
2. Thinking more CPU fixes a disk- or network-bound job.
3. Forgetting that scale-out code must be written to split work. A normal Python script on 10 machines is still a script on one machine.
4. Believing scale out is "free": you pay in network traffic, coordination and operations.

## Interview questions
1. What is the difference between vertical and horizontal scaling? Give pros and cons of each.
2. What is commodity hardware, and why did Hadoop use it?
3. Why does horizontal scaling need software designed for failure?
4. How would you scale an OLTP database vs an analytics workload?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#02-scaling-up-vs-out))
1. A machine fails on average once every 3 years (about 1,000 days). In a cluster of 1,000 such machines, roughly how many fail per day?
2. A job reads 10 TB. One server with 10 disks reads at 1.5 GB/s in total. A 50-server cluster has the same disks in each server. How long does the job take on each? (Ignore the network.)
3. For each, say scale up or scale out and why: (a) a startup's 30 GB Postgres, (b) 5 PB of video-view logs, (c) a bank's account-balance database.

**Next:** [03-distributed-computing-and-cap.md](03-distributed-computing-and-cap.md)

# 05: HDFS, the Hadoop Distributed File System ⭐

> Lesson 3 described a cluster that splits data into pieces, keeps copies on several machines, and has one master that knows where everything is. HDFS is a real system built that way. It is the storage half of Hadoop: it lets 100 ordinary machines look like one very large disk. This lesson goes one idea at a time: blocks, then replicas, then the two kinds of node, then what happens when you read, write, or lose a machine.

## What you'll learn
- What a **block** is, and why HDFS cuts files into 128 MB pieces
- **Replication**: 3 copies of every block, placed with **rack awareness**
- The **NameNode** (the master that keeps the map) and the **DataNodes** (the workers that hold the blocks)
- What happens step by step when you **write** and **read** a file
- How HDFS survives a dead disk, a dead machine, or a dead NameNode
- The `hdfs dfs` commands you will use, and the **small-files problem**

---

## 1. One idea first: HDFS looks like one disk

To you, HDFS looks like an ordinary folder tree:

```
/foodrun/raw/order_date=2026-03-01/orders.csv
/foodrun/raw/order_date=2026-03-02/orders.csv
...
```

You never ask "which machine is this file on?". HDFS answers that for you. Behind the scenes, each file is cut into pieces, and the pieces are spread over many machines.

| You see | HDFS actually does |
|---|---|
| One folder tree, `/foodrun/...` | Keeps the tree (names, folders, permissions) on one master machine |
| One 300 MB file | Stores it as 3 pieces on different machines |
| "Copy this file in" | Cuts it up, sends the pieces out, and makes extra copies |

HDFS was designed for **big files that are written once and read many times**, for example a day of orders or a month of logs. It is not built for a million tiny files or for editing the middle of a file. Section 9 comes back to this.

---

## 2. Blocks: cutting a file into pieces

A **block** is a fixed-size piece of a file. HDFS stores blocks, not whole files.

- The default block size is **128 MB** (it was 64 MB in Hadoop 1).
- A file is cut into 128 MB blocks. The **last block holds only what is left over**; it does not take up a full 128 MB of disk.

**Example: a 300 MB file of FoodRun orders**
```
orders_march.csv  (300 MB)
├── block 1: 128 MB
├── block 2: 128 MB
└── block 3:  44 MB   ← uses 44 MB of disk, not 128
```

**Why such big blocks?** Your laptop's file system uses blocks of a few KB. HDFS uses 128 MB for two reasons:
1. **Less to remember.** The master keeps a list of every block in memory. Big blocks mean a short list.
2. **Less time spent seeking.** A disk wastes a few milliseconds finding the start of a block, then reads fast. With a 128 MB block, that seek is a tiny part of the total time.

**Why blocks at all?** Because a block is also a **unit of parallel work**. A 300 MB file in 3 blocks can be read by 3 machines at the same time. Lesson 6 shows that a MapReduce job starts one map task per block.

### Block math with the mini-project data
The generator in [project/](project/) writes one file per day. Each is about **1.0 MB** (1,063,409 to 1,072,233 bytes):

| Data | Size | Blocks (128 MB) |
|---|---|---|
| One day, `order_date=2026-03-01/orders.csv` | ~1.0 MB | **1** block of ~1.0 MB |
| The whole week, 7 files | ~7.2 MB | **7** blocks, one per file (blocks never hold parts of two files) |
| A year of FoodRun at real scale, say 2 GB per day | 2 GB = 2048 MB | 2048 / 128 = **16** blocks per day |

The second row matters: 7 small files make 7 blocks, even though all 7 together would fit in one. That is the start of the small-files problem (section 9).

---

## 3. Replication: three copies of every block

Machines fail. Lesson 3 said a cluster survives this by keeping **copies**. In HDFS:

- Each block is stored on **3 different machines** by default. The number is the **replication factor**, set by `dfs.replication`.
- If one machine dies, two copies remain, and HDFS makes a new third copy somewhere else.

```
block 1 ──► machine A, machine D, machine E
block 2 ──► machine B, machine D, machine F
block 3 ──► machine C, machine E, machine F
```

The cost: **3 copies use 3× the disk.** A 300 MB file uses 900 MB of raw disk.

### Rack awareness: where the 3 copies go
A **rack** is a cabinet of servers that share one network switch (lesson 3). If the switch fails, the whole rack disappears at once. So HDFS spreads copies across racks:

| Copy | Placed on |
|---|---|
| 1st | The machine that is writing the file (if it is a DataNode), otherwise a random one |
| 2nd | A machine on a **different rack** |
| 3rd | A **different machine on the same rack as the 2nd** |

```
   RACK 1                    RACK 2
┌───────────┐            ┌───────────┐
│ machine A │ ◄─ copy 1  │ machine D │ ◄─ copy 2
│ machine B │            │ machine E │ ◄─ copy 3
│ machine C │            │ machine F │
└───────────┘            └───────────┘
```

This survives the loss of a whole rack (rack 2 dies → copy 1 is still on rack 1). It also keeps network traffic low, because copies 2 and 3 travel over only one cross-rack link.

> **Go deeper: erasure coding (Hadoop 3).** Three full copies cost 200% extra disk. Hadoop 3 added **erasure coding** for cold data: a policy such as RS-6-3 stores 6 data pieces plus 3 parity pieces, so it can lose any 3 and rebuild, at only 1.5× the size (50% extra). The price is more CPU, and reads that need several machines. Hot data usually stays on 3× replication.

---

## 4. The two kinds of node: NameNode and DataNodes

HDFS has the master/worker shape from lesson 3.

| | **NameNode** (master) | **DataNode** (worker) |
|---|---|---|
| How many | One active (plus a standby, section 7) | Many: tens to thousands |
| Stores | **Metadata only**: file names, folders, permissions, and which blocks make up each file and where they are | **The actual block data**, as ordinary files on its local disks |
| Keeps in memory | The whole folder tree and block map | Nothing special |
| Talks to | Clients and DataNodes | Clients, the NameNode, and other DataNodes |

**A library picture.** The NameNode is the catalogue: it tells you "the book is on shelf 4, row 2". The DataNodes are the shelves that hold the books. The catalogue never hands you a book.

### What the NameNode remembers
```
/foodrun/raw/order_date=2026-03-01/orders.csv
    size 1,063,409   replication 3
    block blk_1073741825 → DataNode A, DataNode D, DataNode E
```

The NameNode keeps this map **in memory** so it can answer quickly. To survive a restart, it also writes two files to disk:
- **fsimage**: a full snapshot of the folder tree at one moment.
- **edit log**: every change since that snapshot ("file created", "file deleted").

On startup it loads the fsimage and replays the edit log. Block **locations** are not saved: the DataNodes report them again when they start up (section 6).

### DataNodes check in
Every DataNode sends the NameNode:
- a **heartbeat** every **3 seconds**: "I'm alive";
- a **block report** now and then: "here is every block I hold".

The NameNode never calls a DataNode directly. It sends its orders ("copy block X to machine F", "delete block Y") back in the **replies to heartbeats**.

---

## 5. Writing a file, step by step

You run `hdfs dfs -put orders.csv /foodrun/raw/` on your machine (the **client**).

```
 CLIENT                NAMENODE                 DN1        DN2        DN3
   │ 1. "create file,     │
   │     where do I put   │
   │     block 1?"  ─────►│
   │ ◄──── 2. "DN1, DN2,  │
   │          DN3"        │
   │ 3. send data ───────────────────────────► DN1 ─────► DN2 ─────► DN3
   │                                            (pipeline: each passes it on)
   │ ◄─────────────────────────────────── 4. acks come back DN3 → DN2 → DN1 → client
   │ 5. repeat 1–4 for block 2, block 3 ...
   │ 6. "done" ──────────►│ (NameNode records the file as complete)
```

1. The client asks the NameNode to create the file. The NameNode checks the name is free and that you have permission.
2. For each block, the NameNode picks 3 DataNodes using the rack rules.
3. The client sends the data **only to the first DataNode**. That DataNode saves it and passes it to the second, which passes it to the third. This chain is called the **write pipeline**.
4. Acknowledgements ("got it") flow back along the chain to the client.
5. The client repeats this for each block.
6. The client tells the NameNode the file is closed.

**Key point:** the data never passes through the NameNode. It only hands out addresses. That is why one NameNode can serve a large cluster.

### Write once
HDFS files are **write-once**. After a file is closed you can **append** to the end, but you cannot change bytes in the middle. To "update" a file you write a new one. This rule makes replication simple: three copies never disagree about an edit. You will meet the same rule again in Parquet files and in Delta Lake (Chapter 7), which handles updates by writing new files.

---

## 6. Reading a file, step by step

You run `hdfs dfs -cat /foodrun/raw/order_date=2026-03-01/orders.csv`.

1. The client asks the NameNode: "which blocks make up this file, and where are they?"
2. The NameNode replies with the block list. For each block it lists the DataNodes holding it, **closest first** (same machine, then same rack, then another rack).
3. The client reads each block **directly from the nearest DataNode**.
4. If that DataNode doesn't answer, or the data's checksum is wrong, the client tries the next copy and tells the NameNode about the bad one.

Again, no data goes through the NameNode. Many clients can read different blocks from many DataNodes at once. That is where HDFS gets its speed.

---

## 7. When things break

| What fails | What HDFS does |
|---|---|
| **One disk or one block copy is corrupt** | Each block has a **checksum**. A reader that finds a mismatch uses another copy and reports the bad one. The NameNode makes a fresh copy from a good one |
| **A whole DataNode dies** | Its heartbeats stop. After about **10 minutes 30 seconds** without one (the default), the NameNode marks it dead and copies every block it held from the surviving copies to other machines, until each block has 3 copies again |
| **A whole rack goes dark** | Rack awareness put at least one copy on another rack, so every block is still readable. Re-replication refills the missing copies |
| **The NameNode dies** | See below. In early Hadoop this stopped the whole cluster |

### The NameNode problem, and how it was fixed
In Hadoop 1 there was one NameNode. If it died, nobody could find any block: the data was safe, but the cluster was unusable until it came back. This is called a **single point of failure**.

**The Secondary NameNode is NOT a backup.** The name confuses everyone. It only does housekeeping: it regularly merges the edit log into a fresh fsimage (a **checkpoint**), so the NameNode starts up faster. It cannot take over.

**Hadoop 2 added High Availability (HA):**
```
         ZooKeeper (decides who is active)
           ▲                    ▲
         ZKFC                 ZKFC
           │                    │
   ┌───────────────┐    ┌───────────────┐
   │ ACTIVE        │    │ STANDBY       │
   │ NameNode      │    │ NameNode      │  reads the same edits,
   └──────┬────────┘    └───────▲───────┘  ready to take over
          │ writes edits        │ reads edits
          ▼                     │
   ┌──────────────────────────────────────┐
   │ JournalNodes (3 or 5 small machines)  │  shared edit log
   └──────────────────────────────────────┘
   DataNodes send heartbeats and block reports to BOTH NameNodes
```

- The **active** NameNode writes every change to a group of **JournalNodes** (this setup is called the Quorum Journal Manager, QJM).
- The **standby** reads those changes and keeps an identical copy of the map in memory.
- A small process called **ZKFC** (ZooKeeper Failover Controller) on each NameNode uses **ZooKeeper** to decide which one is active. If the active one dies, the standby takes over in seconds.
- Hadoop 3 allows more than one standby.

> **Go deeper: Federation.** The NameNode holds every file name in memory, so its RAM limits how many files a cluster can hold. **HDFS Federation** runs several independent NameNodes, each owning part of the folder tree (for example `/foodrun` and `/logs`), sharing the same DataNodes.

### Safe mode
When the NameNode starts, it waits in **safe mode**: it is read-only until enough DataNodes have reported their blocks. You may see `Name node is in safe mode` if you try to write too soon after a restart. Wait, or check with `hdfs dfsadmin -safemode get`.

### HDFS and CAP
Lesson 3's CAP theorem asked: during a network split, stay **consistent** or stay **available**? HDFS picks **consistency**. There is exactly one active NameNode, and one source of truth about every file. If the active NameNode can't be reached, writes stop rather than risk two versions of the truth. HDFS is usually described as **CP**.

---

## 8. The `hdfs dfs` commands

You talk to HDFS with `hdfs dfs <command>`. The commands copy Linux ones (Chapter 3), with a dash in front.

> **These outputs are illustrative.** This repo does not run an HDFS cluster, so the outputs below show the shape you will see on a real cluster (user `de`, group `supergroup`). Your dates, sizes and names will differ. The commands themselves are standard Hadoop 3 commands.

### Make folders and copy files in
```bash
hdfs dfs -mkdir -p /foodrun/raw/order_date=2026-03-01     # -p: create parent folders too
hdfs dfs -put data/generated/order_date=2026-03-01/orders.csv /foodrun/raw/order_date=2026-03-01/
hdfs dfs -put -f ...          # -f: overwrite if the file is already there
hdfs dfs -copyFromLocal ...   # same as -put
```

### List
```bash
hdfs dfs -ls /foodrun/raw
```
```
Found 7 items
drwxr-xr-x   - de supergroup          0 2026-03-08 09:00 /foodrun/raw/order_date=2026-03-01
drwxr-xr-x   - de supergroup          0 2026-03-08 09:00 /foodrun/raw/order_date=2026-03-02
...
```
```bash
hdfs dfs -ls /foodrun/raw/order_date=2026-03-01
```
```
Found 1 items
-rw-r--r--   3 de supergroup    1063409 2026-03-08 09:00 /foodrun/raw/order_date=2026-03-01/orders.csv
```

How to read a line:

| Column | Example | Meaning |
|---|---|---|
| 1 | `-rw-r--r--` | Permissions, as in Linux (`d` = directory) |
| 2 | `3` | **Replication factor.** Folders show `-`, because folders have no blocks |
| 3, 4 | `de supergroup` | Owner and group |
| 5 | `1063409` | Size in bytes (one copy) |
| 6, 7 | `2026-03-08 09:00` | Last modified |
| 8 | path | The file |

### Look inside
```bash
hdfs dfs -cat  /foodrun/raw/order_date=2026-03-01/orders.csv | head -3
hdfs dfs -tail /foodrun/raw/order_date=2026-03-01/orders.csv      # last 1 KB
```
```
1001,07:27:19,Mumbai,4,Slice Street,Pizza,3359,DELIVERED,UPI,250
...
```
(The first line is real: it is the first line the generator writes.)

### Sizes and space
```bash
hdfs dfs -du -h /foodrun/raw
```
```
1.0 M  3.0 M  /foodrun/raw/order_date=2026-03-01
1.0 M  3.1 M  /foodrun/raw/order_date=2026-03-02
...
```
The first number is the data size; the second is the **raw disk used including all replicas** (about 3×). Also useful: `hdfs dfs -df -h /` (free space in the cluster) and `hdfs dfs -count /foodrun` (folders, files, bytes).

### Move, copy, delete, get back
```bash
hdfs dfs -mv  /foodrun/raw/old /foodrun/archive/old    # move or rename (metadata only: instant)
hdfs dfs -cp  /foodrun/raw/a.csv /foodrun/backup/      # real copy: data is read and written again
hdfs dfs -get /foodrun/out/city_count ./               # copy to your local disk (= -copyToLocal)
hdfs dfs -rm  /foodrun/tmp/test.csv                    # goes to .Trash if trash is enabled
hdfs dfs -rm -r -skipTrash /foodrun/tmp                # delete a folder for good: careful!
```

### Change replication, and inspect blocks
```bash
hdfs dfs -setrep -w 2 /foodrun/archive         # 2 copies for old data; -w waits until done
hdfs dfs -stat "%r %o %b" /foodrun/raw/order_date=2026-03-01/orders.csv
                                               # replication, block size, bytes
hdfs fsck /foodrun/raw -files -blocks -locations   # every file, its blocks, and which DataNodes hold them
hdfs dfsadmin -report                          # admin view: every DataNode, its disk use, live or dead
```

### Web pages
| UI | Default port (Hadoop 3) | Shows |
|---|---|---|
| NameNode | **9870** (it was 50070 in Hadoop 2) | Live/dead DataNodes, capacity, a file browser |
| YARN ResourceManager | **8088** | Running jobs (lesson 7) |

---

## 9. The small-files problem

Every file, folder and block is an object in the NameNode's memory. A common rule of thumb is about **150 bytes of NameNode RAM per object** ⚠️ VERIFY (it is a widely quoted estimate, not an exact figure).

Compare two ways to store 1 TB:

| Layout | Files | Blocks | Objects in NameNode memory |
|---|---|---|---|
| 8,192 files of 128 MB | 8,192 | 8,192 | ~16 thousand |
| 100 million files of 10 KB | 100 million | 100 million | ~200 million |

At ~150 bytes each, the second layout needs tens of GB of NameNode RAM for the same data. It is also slow to process: a MapReduce job starts one map task per file (lesson 6), so 100 million tiny tasks spend more time starting up than working.

**Where small files come from:** streaming jobs that write a file every few seconds; partitioning by too fine a column (lesson 12); many reducers each writing a tiny output.

**Fixes:**
- **Compact**: merge small files into big ones on a schedule (Hive `INSERT OVERWRITE`, Spark `coalesce`, Delta `OPTIMIZE` in Chapter 7).
- Write fewer, bigger files in the first place: batch for longer; choose coarser partitions.
- Pack them into a container format: SequenceFile, or **HAR** (Hadoop Archive) files.

FoodRun's week is 7 files of ~1 MB. That is fine for learning, but a real cluster would rather see one file per day of at least a few hundred MB.

---

## 10. HDFS today

| Then (on-prem Hadoop) | Now (cloud) |
|---|---|
| HDFS on the same machines that run the jobs: **data locality** | **Object storage** (S3, ADLS, GCS) separate from compute |
| NameNode holds the folder tree | The cloud service keeps the object index; no NameNode to run |
| 3× replication on your disks | The cloud provider handles durability |
| Cluster runs all the time | Compute starts when needed and stops after |

The ideas survive: files are still split into chunks that are read in parallel, files are still immutable, and folder layouts like `order_date=2026-03-01/` still guide queries. Spark can read `hdfs://...`, `s3://...` or `abfss://...` paths the same way. Databricks (Chapter 6) stores tables in cloud object storage.

---

## Common mistakes
1. **Calling the Secondary NameNode a backup.** It only makes checkpoints. High availability needs a **Standby** NameNode.
2. **Thinking a 1 MB file uses a 128 MB block's worth of disk.** The last (or only) block uses only its real size. The cost of small files is NameNode memory and task count, not wasted disk.
3. **Thinking data flows through the NameNode.** Clients read and write blocks directly on DataNodes.
4. **Forgetting replication when sizing a cluster.** 100 TB of data at replication 3 needs 300 TB of raw disk, plus free space.
5. **Trying to edit a file in place.** HDFS is write-once (append only). Write a new file instead.
6. **`-rm -r -skipTrash` on the wrong folder.** Without trash there is no undo.

## Interview questions
1. How does HDFS store a 1 GB file? How many blocks, and how much raw disk at replication 3?
2. What does the NameNode store, and what does a DataNode store? Why is the NameNode kept in memory?
3. Explain rack awareness. Where do the three replicas go, and why?
4. Walk through an HDFS write and an HDFS read. Does data pass through the NameNode?
5. What is the Secondary NameNode? How does NameNode high availability work?
6. What happens when a DataNode dies?
7. What is the small-files problem, and how do you fix it?
8. Why is the HDFS block size so much larger than a local file system's?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#05-hdfs))
1. A 1 GB (1024 MB) file is stored with a 128 MB block size and replication 3. How many blocks? How many block copies in total? How much raw disk? Now do the same for a 200 MB file.
2. The cluster has 2 racks. A client running on DataNode A (rack 1) writes a file. Where do the 3 copies of each block go?
3. Read this line and say what each part means: `-rw-r--r--   2 de supergroup  52428800 2026-03-08 10:15 /foodrun/archive/feb.csv`. How much raw disk does the file use?
4. FoodRun's streaming job writes a 50 KB file every 10 seconds, all day. How many files is that per day? How many per year? What would you do about it?
5. A DataNode holding 4,000 blocks loses power. Describe what happens over the next 15 minutes.

**Next:** [06-mapreduce.md](06-mapreduce.md)

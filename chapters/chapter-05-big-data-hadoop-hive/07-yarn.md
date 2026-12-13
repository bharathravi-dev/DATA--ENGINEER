# 07: YARN, the cluster's resource manager ⭐

> A cluster has 100 machines, each with some CPU cores and memory. Today three teams want to use them: a MapReduce job, a Hive query, and a Spark job. Who decides which job gets which machine, and how much of it? In Hadoop 2 and later, that is **YARN** (Yet Another Resource Negotiator). This lesson is short, because YARN has one job: share the cluster's CPU and memory fairly among many applications.

## What you'll learn
- Why Hadoop 1 needed fixing, and what YARN changed
- The four parts of YARN: **ResourceManager**, **NodeManager**, **ApplicationMaster**, **container**
- What happens, step by step, when you submit a job
- The three **schedulers** (FIFO, Capacity, Fair) and when each fits
- The `yarn` commands you will use, and where YARN still matters today

---

## 1. The problem YARN solved

In **Hadoop 1**, one master process, the **JobTracker**, did two jobs at once:
1. managing the cluster's resources (which machine has free slots), and
2. tracking every task of every MapReduce job (start, progress, retry).

That caused three problems:

| Problem | Why |
|---|---|
| **It couldn't grow** | Around a few thousand machines, one JobTracker could not keep up with all the tasks ⚠️ VERIFY (the commonly quoted limit is about 4,000 nodes) |
| **MapReduce only** | The cluster could run nothing else. Spark, or any other engine, needed its own separate cluster |
| **Wasted slots** | Each machine had fixed "map slots" and "reduce slots". When only map work was waiting, the reduce slots sat empty |

**Hadoop 2 (2013) split the JobTracker in two:**
- **resource management** went to a new, general-purpose layer: **YARN**;
- **tracking one job's tasks** went to a small per-job process: the **ApplicationMaster**.

Now MapReduce is just one kind of application running on YARN. Spark, Tez (used by Hive), and others can share the same cluster and the same HDFS data.

```
 Hadoop 1                          Hadoop 2+
┌──────────────────┐              ┌─────────┬──────┬──────┬───────┐
│    MapReduce     │              │MapReduce│ Tez  │Spark │ other │
│ (compute AND     │              ├─────────┴──────┴──────┴───────┤
│  resources)      │      ──►     │      YARN (resources)          │
├──────────────────┤              ├────────────────────────────────┤
│      HDFS        │              │      HDFS (storage)            │
└──────────────────┘              └────────────────────────────────┘
```

---

## 2. The four parts

| Part | How many | Job |
|---|---|---|
| **ResourceManager (RM)** | One active per cluster (plus a standby) | The boss of the cluster's resources. Knows how much CPU and memory every machine has free, and decides which application gets what |
| **NodeManager (NM)** | One on every worker machine | Reports the machine's free resources to the RM. Starts, watches and kills containers on its machine |
| **ApplicationMaster (AM)** | **One per application** (per job) | Plans that one job: asks the RM for containers, tells NodeManagers what to run in them, tracks progress, retries failed tasks |
| **Container** | Many | A slice of one machine: some memory and some CPU cores (vcores), e.g. "4 GB, 2 vcores on machine 17". Every task runs inside one |

The ResourceManager itself has two main parts:
- the **Scheduler**, which only decides who gets resources (section 4);
- the **ApplicationsManager**, which accepts new jobs and starts each job's ApplicationMaster (restarting it if it fails).

**A restaurant picture.** The ResourceManager is the restaurant manager who assigns tables. Each NodeManager is a section of tables. Each arriving party (application) gets its own waiter (ApplicationMaster), who asks the manager for tables and then looks after that party only. A container is one table.

HDFS sits next to all this. On a classic cluster, each worker runs **both a DataNode and a NodeManager**, so tasks can run on the machine that already holds their block (**data locality**, lesson 3).

---

## 3. Submitting a job, step by step

You submit the Streaming job from lesson 6:

```
 CLIENT          RESOURCEMANAGER           NODEMANAGER (machine 5)    NODEMANAGERS (others)
   │ 1. submit job ──►│
   │                  │ 2. "start an AM" ─────►│ AM container starts
   │                  │◄──── 3. AM registers,  │
   │                  │      asks: "8 map containers,
   │                  │      near these blocks, 1 GB each"
   │                  │──── 4. grants containers on machines 2, 3, 7 ...
   │                  │                        │── 5. AM tells NMs ──────► map tasks run
   │                  │                        │◄─ 6. progress / failures ─┤ (AM retries any failures)
   │                  │                        │   ... then asks for reduce containers ...
   │◄──────────────────────────────────────────│ 7. job done; AM unregisters, containers freed
```

1. The client sends the job (code, config) to the ResourceManager.
2. The RM finds room on some machine and starts the job's **ApplicationMaster** in a container there.
3. The AM registers with the RM and asks for the containers it needs. For MapReduce, it asks for one per map task, **preferably on machines that hold the input blocks**.
4. The scheduler grants containers as resources become free.
5. The AM contacts those machines' NodeManagers, which start the tasks inside the containers.
6. Tasks report to the AM. If a task fails, the AM asks for another container and retries it.
7. When all tasks are done, the AM tells the RM it has finished, and every container is released.

Note that the ResourceManager **never tracks individual tasks**. That work is spread across one AM per job, which is why YARN can grow to much larger clusters than the old JobTracker.

---

## 4. Schedulers: who goes first?

When several jobs want more resources than the cluster has, the **scheduler** decides. YARN ships three:

### FIFO (first in, first out)
Jobs run in the order they arrive. The first job can take the whole cluster.
- ✅ Simple.
- ❌ A 3-hour batch job blocks a 10-second query that arrived just after it.
- Use: a single-user test cluster.

### Capacity Scheduler
The cluster is divided into **queues**, each guaranteed a share. This is the **default in Apache Hadoop**.

```
root (100%)
├── etl        60%   ← nightly FoodRun loads
├── analytics  30%   ← analysts' Hive queries
└── adhoc      10%   ← everyone else
```
- Each queue always gets at least its share when it has work.
- A queue may **borrow** idle capacity from others (up to a maximum you set), and gives it back when they need it.
- Use: many teams sharing one cluster, each paying for a share.

### Fair Scheduler
Resources are split so every running job gets, **on average over time, an equal share**. A new small job gets resources quickly instead of waiting behind a big one. It also supports queues with weights. It was the default in Cloudera's distribution ⚠️ VERIFY.
- Use: a mix of long batch jobs and short interactive queries.

| | FIFO | Capacity | Fair |
|---|---|---|---|
| Idea | Arrival order | Guaranteed share per queue | Equal share per job, over time |
| Small job behind a big one | Waits | Fast if its queue has room | Fast |
| Good for | Testing | Multi-team clusters with budgets | Mixed interactive and batch work |

Today Capacity and Fair have grown alike: both have queues, borrowing, and limits. In an interview, explain the idea, then say which one your cluster used and why.

---

## 5. When YARN parts fail

| Fails | What happens |
|---|---|
| **A container (task)** | The ApplicationMaster asks for a new container and reruns the task |
| **A NodeManager (machine)** | Its heartbeats to the RM stop. The RM marks it lost and tells the affected AMs, which rerun those tasks elsewhere |
| **An ApplicationMaster** | The RM's ApplicationsManager restarts it (a limited number of times). Depending on the engine, the job resumes or starts over |
| **The ResourceManager** | With **RM high availability**, a standby RM takes over. **ZooKeeper** decides which RM is active, as with the NameNode in lesson 5 |

---

## 6. YARN commands

> **Read-along.** These are standard YARN commands. The outputs below are illustrative (no cluster runs in this repo).

```bash
yarn application -list                         # running applications
yarn application -list -appStates ALL          # include finished and failed ones
yarn application -status application_1741420000000_0042
yarn application -kill   application_1741420000000_0042
yarn logs -applicationId application_1741420000000_0042 | less   # all container logs for one job
yarn node -list                                # worker machines and their state
yarn queue -status etl                         # one queue's capacity and use
```
```
Total number of applications (application-types: [], states: [SUBMITTED, ACCEPTED, RUNNING] and tags: []):1
                Application-Id      Application-Name    Application-Type      User     Queue    State     Final-State   Progress   Tracking-URL
application_1741420000000_0042   streamjob123.jar               MAPREDUCE        de       etl  RUNNING       UNDEFINED        45%   http://...
```

- Every job gets an ID: `application_<RM start time>_<number>`.
- An application stuck in **ACCEPTED** means it is waiting for resources: its queue is full, or the cluster is busy. This is the most common "my job isn't starting" cause.
- The ResourceManager web UI is on port **8088**: every application, its queue, its logs, and the cluster's free memory.

`yarn logs` is how you debug a failed job: the real error (a Python traceback from your mapper, a Java out-of-memory error) is in the container logs, not in the client's output.

---

## 7. YARN today

| Where | Who manages resources |
|---|---|
| On-prem Hadoop (Cloudera and others) | **YARN** still runs Hive, Spark and MapReduce |
| AWS EMR | YARN, on cloud machines |
| Databricks (Chapter 6) | Databricks' own cluster manager; you pick a cluster size, not YARN queues |
| Spark on Kubernetes | Kubernetes schedules Spark's driver and executors as pods |

Spark can run on YARN, on Kubernetes, or on its own standalone manager. The ideas map across directly:

| YARN | Spark (Chapter 8) | Kubernetes (Chapter 19) |
|---|---|---|
| ApplicationMaster | Driver | Driver pod |
| Container | Executor | Executor pod |
| Queue | Pool / cluster | Namespace with resource quota |

---

## Common mistakes
1. **Thinking YARN stores data.** YARN manages CPU and memory. HDFS stores data.
2. **Thinking the ResourceManager tracks every task.** Each job's ApplicationMaster does that.
3. **Looking for the error in the client output.** The real error is in the container logs: `yarn logs -applicationId ...`.
4. **Asking for huge containers "to be safe".** Containers that are too big leave the cluster idle while other jobs sit in ACCEPTED.
5. **Mixing up Hadoop 1 and 2 names.** JobTracker and TaskTracker are Hadoop 1. ResourceManager and NodeManager are YARN.

## Interview questions
1. What is YARN, and why was it introduced in Hadoop 2?
2. Explain the ResourceManager, NodeManager, ApplicationMaster and container.
3. Walk through what happens when a job is submitted to YARN.
4. Compare the FIFO, Capacity and Fair schedulers.
5. A job has been in ACCEPTED state for 20 minutes. What do you check?

## Try it yourself (answers in [16-solutions.md](16-solutions.md#07-yarn))
1. Each worker machine gives YARN 64 GB of memory and 16 vcores. A Spark job asks for executor containers of 8 GB and 4 vcores. How many fit on one machine? Which resource runs out first?
2. FoodRun's cluster has two teams: a nightly ETL that must finish by 6 am, and analysts running short queries during the day. Which scheduler and what queue setup would you choose?
3. Match each Hadoop 1 part with what replaced it in YARN: JobTracker (resource half), JobTracker (job-tracking half), TaskTracker, map/reduce slot.

**Next:** [08-why-spark-replaced-mapreduce.md](08-why-spark-replaced-mapreduce.md)

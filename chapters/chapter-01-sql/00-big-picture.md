# 00: The Big Picture

> 🟢 **Start here if you are completely new.** No code in this lesson, just the words and pictures that every later lesson assumes you know. This is [Chapter 0, section 0.1](../../DATA_ENGINEERING_ROADMAP.md#chapter-0-prerequisites--software-setup-) of the roadmap.

## What you'll learn
- What a **client**, **server**, **network**, **file** and **database** are, using one FoodRun order
- What **"the cloud"** really means: renting someone else's computers by the hour
- **Data engineer vs data analyst vs data scientist vs ML engineer**: who does what
- The **data lifecycle**: source → ingest → store → transform → serve → monitor
- **Batch vs streaming**, in one sentence each

**Time:** about 45 minutes. **You need:** nothing installed.

---

## Meet FoodRun

All through this course we use **FoodRun**, a made-up food-delivery app (think of apps like Swiggy or Zomato). Customers order food from restaurants, and delivery riders bring it to them. It runs in four cities: Bangalore, Chennai, Hyderabad and Mumbai.

We will follow **one order** through this lesson:

> Priya opens FoodRun on her phone in Bangalore at 8:05 pm and orders one Masala Dosa for ₹120.

Each section below answers one question about what happens to that order.

---

## 1. Where does the order go? Client, server, network, file, database

Five words come up in almost every lesson. Learn them one at a time.

### 1.1 Client
**A client is the program that asks for something.**
Priya's FoodRun app is a client. When she taps "Place order", the app *asks* FoodRun to save her order. Your web browser is also a client.

### 1.2 Server
**A server is a computer (and the program on it) that waits for requests and answers them.**
FoodRun's server receives Priya's request, checks that the restaurant is open, and replies "Order placed ✅". A server is usually just an ordinary computer that sits in a big building called a **data centre** and never gets switched off.

### 1.3 Network
**A network is the set of connections that carries messages between computers.**
Priya's request travels from her phone, over mobile data, across the **internet** (the biggest network of all) to FoodRun's server. The reply comes back the same way.

### 1.4 File
**A file is a named piece of data saved on a disk**, like `menu.csv` or `photo.jpg`.
Files are simple, but they don't help much when many people change the data at the same time. If two customers order the last dosa at the same moment, a plain file can't stop both orders from going through.

### 1.5 Database
**A database is organised storage that many programs can read and change safely at the same time.**
FoodRun's server saves Priya's order as one new row in the `orders` table of its database. The database makes sure that row is saved completely or not at all, even if the power goes out. You'll learn much more about this in [lesson 01](01-introduction-to-databases.md).

### Putting the five together

```
 Priya's phone               the internet               FoodRun's data centre
┌─────────────┐  request   ┌─────────────┐  request   ┌─────────────┐  save row  ┌────────────┐
│ FoodRun app │ ─────────► │   NETWORK   │ ─────────► │   SERVER    │ ─────────► │  DATABASE  │
│  (CLIENT)   │ ◄───────── │             │ ◄───────── │             │ ◄───────── │  (orders)  │
└─────────────┘   reply    └─────────────┘   reply    └─────────────┘    "ok"    └────────────┘
                                                             │ writes logs
                                                             ▼
                                                      ┌─────────────┐
                                                      │    FILES    │  app_log_2026-12-17.txt
                                                      └─────────────┘
```

**Everyday comparison:** in a restaurant, you (the **client**) give your order to the waiter, who walks across the floor (the **network**) to the kitchen (the **server**). The kitchen writes the order in its order book (the **database**), and old receipts get stuffed in a box (the **files**).

> ⚠️ **Common mistake:** thinking "server" means a special, magical machine. A server is a *role*, not a type of hardware. Your own laptop becomes a server the moment you run PostgreSQL on it in [lesson 02](02-setup-and-sample-data.md). The `psql` window you type into is the client.

**Quick check:** when you open a website, which part is the client and which is the server? *(Answer at the end.)*

---

## 2. Where is FoodRun's server? "The cloud"

**"The cloud" means renting someone else's computers, by the hour, over the internet, instead of buying your own.**

Before the cloud, FoodRun would have had to buy servers, find a room to keep them cool, and hire people to fix them. Today it can rent them from a **cloud provider**. The three biggest are:

| Provider | Short name |
|---|---|
| Amazon Web Services | AWS |
| Microsoft Azure | Azure |
| Google Cloud Platform | GCP |

**Everyday comparison:** buying a server is like buying a car. Renting from the cloud is like booking a cab: you pay only for the trip, and someone else looks after the engine.

### Why FoodRun likes renting

| Situation | Own computers | Cloud |
|---|---|---|
| Starting the company | Buy servers before the first order | Rent one small server today |
| Friday dinner rush, 5× more orders | Need 5× more servers all year | Rent extra servers for 3 hours, then give them back |
| Running a big report once a month | Machines sit idle the other 29 days | Rent a big machine for one hour |
| A disk breaks | Your problem | The provider's problem |

### The catch
The meter keeps running until you switch things off. Forgetting a large server over a weekend is the classic beginner mistake, and it shows up on the bill. That is why the roadmap's [safety habits](../../DATA_ENGINEERING_ROADMAP.md#chapter-0-prerequisites--software-setup-) say: **set a billing alert before you create anything, and turn things off when you finish.**

> ⚠️ **Common mistake:** thinking "the cloud" is one place or one product. It is many data centres, run by many companies, all over the world. Your data still lives on a real disk in a real building; you just don't own it.

<details>
<summary><b>Go deeper (optional): IaaS, PaaS and SaaS</b></summary>

Cloud services are often grouped by how much the provider looks after for you:

- **IaaS** (Infrastructure as a Service): you rent a bare computer and install everything yourself. Example: an AWS EC2 virtual machine.
- **PaaS** (Platform as a Service): the provider runs the software too; you just use it. Example: a managed PostgreSQL database, or Databricks.
- **SaaS** (Software as a Service): a finished app you log in to. Example: Gmail.

Data engineers mostly use PaaS. You'll meet the real services in [Chapter 18](../chapter-18-cloud-platforms/README.md).
</details>

**Quick check:** FoodRun needs a big machine for 2 hours every Sunday night. Should it buy one or rent one? *(Answer at the end.)*

---

## 3. Who uses Priya's order? Four data jobs

Priya's order is one row. FoodRun gets hundreds of thousands of rows a day. Four kinds of people turn those rows into something useful. People mix these titles up all the time, so here is the simplest way to tell them apart: **look at what each one produces.**

| Role | The question they own | What they produce | Main tools |
|---|---|---|---|
| **Data engineer** | "Is the right data in the right place, clean and on time?" | **Pipelines**: programs that move and clean data every day | SQL, Python, Spark, Airflow, cloud |
| **Data analyst** | "What happened, and why?" | **Answers and dashboards**: "Orders in Chennai fell 8% last week" | SQL, Excel, Power BI or Tableau |
| **Data scientist** | "What will happen?" | **Models and experiments**: "This order will take 34 minutes to arrive" | Python, statistics, notebooks |
| **ML engineer** | "Can the prediction run inside the app for every order?" | **Production ML systems**: the model running live, fast and monitored | Python, model serving, MLOps tools |

### The relay race

Think of it as a relay. Each person passes the baton to the next:

```
 data engineer ──► data analyst
       │              "Which city had the most late deliveries?"
       │
       └─────────► data scientist ──► ML engineer
                      builds a            puts that model inside the
                      "delivery time"     app, so Priya sees "Arriving
                      prediction model    in 34 min" when she orders
```

Everyone after the data engineer depends on the data engineer. If the pipeline breaks at night, the analyst's dashboard is empty in the morning and the model is trained on old data. **That is why this course exists.**

> ⚠️ **Common mistake:** thinking these are fixed, separate jobs everywhere. In a small company one person may do all four. In a big company there may be ten more titles (analytics engineer, platform engineer, BI developer…). Use the table to understand the *work*, not to argue about titles.

**Quick check:** match each task to a role: (a) "Build a job that copies yesterday's orders into the warehouse by 6 am", (b) "Find out why Mumbai revenue dropped in March", (c) "Predict which customers will stop ordering". *(Answers at the end.)*

---

## 4. What happens to the order next? The data lifecycle

The **data lifecycle** is the path data takes from the moment it is created to the moment someone uses it. A data engineer looks after this whole path. It has six stages:

```
 SOURCE ──► INGEST ──► STORE ──► TRANSFORM ──► SERVE ──► (people & apps use it)
    ▲                                                        │
    └──────────────────────  MONITOR  (watches every step) ──┘
```

Here is Priya's order going through each stage:

| # | Stage | In plain words | What happens to Priya's order | Where you'll learn it |
|---|---|---|---|---|
| 1 | **Source** | Where data is born | A new row appears in FoodRun's `orders` database at 8:05 pm | [Ch 1](README.md) (databases) |
| 2 | **Ingest** | Copy it out to where analysis happens | At 1 am, a job copies all of yesterday's orders out of the app database | [Ch 2](../chapter-02-python/README.md), [Ch 13](../chapter-13-kafka-event-streaming/README.md) |
| 3 | **Store** | Keep it safely, cheaply, for years | The copy is saved as files in a **data lake** | [Ch 7](../chapter-07-lakehouse-delta-lake/README.md) |
| 4 | **Transform** | Clean, fix and combine | Remove duplicates, convert the time to UTC, join with the `restaurants` table, total revenue per city | [Ch 4](../chapter-04-data-modeling/README.md), [Ch 9](../chapter-09-spark-dataframes-sql/README.md), [Ch 17](../chapter-17-dbt-cloud-warehouses/README.md) |
| 5 | **Serve** | Put it where people and apps can use it | A `daily_city_revenue` table feeds the dashboard the analyst opens at 9 am | [Ch 30](../chapter-30-bi-reporting-dashboards/README.md) |
| 6 | **Monitor** | Check every step worked | An alert fires if the 1 am job failed or if yesterday has 0 orders | [Ch 16](../chapter-16-airflow-orchestration/README.md), [Ch 20](../chapter-20-data-quality-governance-observability/README.md) |

**Why not just let the analyst query the app's database directly?** Because the app database is busy taking orders like Priya's. A heavy report could slow it down, and customers would wait. So we copy the data out (ingest) and do the heavy work somewhere else. Lesson 01 calls these two kinds of databases [OLTP and OLAP](01-introduction-to-databases.md#4-oltp-vs-olap).

> ⚠️ **Common mistake:** forgetting **monitor**. A pipeline that silently stops is worse than one that crashes loudly, because people keep trusting yesterday's numbers.

**Quick check:** "Convert all order times from IST to UTC." Which stage is that? *(Answer at the end.)*

---

## 5. How often does the data move? Batch vs streaming

In one sentence each:

- **Batch:** collect data for a while, then process it all at once on a schedule (every hour or every day).
- **Streaming:** process each piece of data within seconds of it arriving, all day long.

| | Batch | Streaming |
|---|---|---|
| FoodRun example | "Revenue per city for yesterday", ready by 6 am | "Where is my rider right now?" on Priya's map |
| How fresh | Minutes to a day old | Seconds old |
| How hard | Easier to build, test and re-run | Harder: it never stops, and late or duplicate events must be handled |
| Everyday comparison | The postman brings all of today's letters at once | A phone call: you hear each word as it's spoken |
| Where you'll learn it | Ch 2, 8, 9, 16 | [Ch 13](../chapter-13-kafka-event-streaming/README.md), [Ch 14](../chapter-14-structured-streaming-cdc/README.md), [Ch 35](../chapter-35-flink-managed-streaming/README.md) |

**Rule of thumb:** start with batch. Use streaming only when someone truly needs the answer within seconds (rider location, fraud checks, surge pricing). Most company reports are batch, and that is fine.

> ⚠️ **Common mistake:** thinking streaming is always "better" because it's newer and faster. It costs more to run and is harder to fix. A daily report that is 8 hours old is perfectly good if people only read it once a day.

**Quick check:** FoodRun wants to block a stolen card *before* the order is accepted. Batch or streaming? *(Answer at the end.)*

---

## 6. The whole picture on one page

```
 Priya's phone (CLIENT)
        │  over the NETWORK
        ▼
 FoodRun SERVER ──► app DATABASE  ◄── SOURCE
  (rented in the CLOUD)        │
                               │  INGEST   (batch every night, or streaming every second)
                               ▼
                         data lake files  ◄── STORE
                               │
                               │  TRANSFORM (clean, join, total)
                               ▼
                    warehouse tables  ◄── SERVE ──► analyst's dashboard
                               │                ──► data scientist's model ──► ML engineer ──► app
                               ▼
                MONITOR: alerts if any step is late, empty or wrong
```

**The data engineer builds and looks after every arrow in this picture.**

---

## Common mistakes
- Thinking a server is special hardware. It's a role: any computer that answers requests.
- Treating a folder of CSV files like a database. Files don't stop two people from changing the same data at once.
- Leaving cloud machines running after practice. Set a billing alert first.
- Mixing up analyst (explains the past) and scientist (predicts the future).
- Running heavy reports on the app's live database instead of copying the data out first.
- Choosing streaming when a daily batch would do.

## Quick check answers
1. **Website:** your browser is the client; the computer that sends back the page is the server.
2. **Sunday-night machine:** rent it. It's idle the other 166 hours of the week, and a rented machine stops costing money when you turn it off.
3. **Roles:** (a) data engineer, (b) data analyst, (c) data scientist (and an ML engineer if the prediction must run live in the app).
4. **IST → UTC:** transform.
5. **Stolen card:** streaming. A batch job tomorrow morning is too late; the food is already delivered.

## Try it yourself
1. Pick an app you use every day (a bank app, a cab app). Name its client, server and database, and one thing it probably does in batch and one in streaming.
2. Write the six lifecycle stages for this sentence: "A cab company wants a dashboard of average trip time per city, every morning."
3. Look up a data engineer job post and a data analyst job post. Underline the tools in each. Which ones overlap?

**Next:**
- Set up your laptop with the [Chapter 0 software checklist](../../DATA_ENGINEERING_ROADMAP.md#02-software-overview-install-and-test-each). The setup lessons are [Ch 3 lesson 1](../chapter-03-linux-shell/01-why-linux-and-setup.md) (terminal), [Ch 2 lesson 1](../chapter-02-python/01-why-python-and-setup.md) (Python) and [Ch 1 lesson 2](02-setup-and-sample-data.md) (a database).
- Then start SQL with [01-introduction-to-databases.md](01-introduction-to-databases.md).

---

**Next:** [01: Introduction to Databases](01-introduction-to-databases.md)

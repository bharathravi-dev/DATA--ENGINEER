# 14: Jobs and workflows ⭐

> A notebook you run by hand is an experiment. A **job** is the same code running **every day at 06:00, in the right order, retrying when something flaky happens, and telling you when it fails**. Lakeflow Jobs (often still called "Workflows") is Databricks' built-in scheduler. This lesson builds FoodRun's nightly job: bronze first, then the pipeline.

## What you'll learn
- Jobs, tasks and task types
- Dependencies (`depends_on`) and **run if** conditions
- **Retries** and timeouts
- Parameters, **dynamic value references** and **task values**
- Schedules and **file arrival triggers**
- **Condition** and **For each** tasks
- Job compute vs serverless, **repair runs**, and notifications
- FoodRun's real job definition, line by line

> Read-along with ⚠️ VERIFY marks: the job file `project/databricks/resources/foodrun.yml` has not been deployed. The settings are checked against the Databricks docs (2026-12-13).

---

## 1. Job = a graph of tasks

**Analogy:** a job is a **kitchen order ticket**. Each line is a **task** (make the dough, add toppings, bake). Some lines must wait for others (you can't bake before the toppings go on). The ticket also says *when* to start and *who to shout at* if the oven breaks.

```
foodrun-daily (job)
  ┌───────────────────┐       ┌───────────────────┐
  │ bronze_autoloader │ ────► │ refresh_pipeline  │
  │ (notebook task)   │       │ (pipeline task)   │
  └───────────────────┘       └───────────────────┘
```

Common **task types**:

| Task type | Runs | FoodRun use |
|---|---|---|
| **Notebook** | A notebook | `01_autoloader_bronze.py` |
| **Pipeline** | A Lakeflow Declarative Pipeline update (lesson 15) | `foodrun-pipeline` |
| **Python script / Python wheel** | A `.py` file or packaged code | Shared library code (Chapter 19) |
| **SQL** | A query, file or dashboard refresh on a SQL warehouse | Refresh a gold dashboard |
| **dbt** | A dbt project | Chapter 17 |
| **Run Job** | Another job | Reuse a shared "refresh dimensions" job |
| **If/else condition** | Nothing; checks a value and picks a branch | "Did today's file have rows?" |
| **For each** | Another task, once per item in a list | Load each city's file |

---

## 2. Dependencies and "run if"

`depends_on` draws the arrows. A task starts when the tasks it depends on finish **and** its **run if** condition is true.

| `run_if` value | Run this task when the upstream tasks… |
|---|---|
| `ALL_SUCCESS` *(default)* | all succeeded |
| `AT_LEAST_ONE_SUCCESS` | at least one succeeded |
| `NONE_FAILED` | none failed (some may have been skipped) |
| `ALL_DONE` | all finished, whatever the result |
| `AT_LEAST_ONE_FAILED` | at least one failed |
| `ALL_FAILED` | all failed |

Two common uses:
- A **cleanup** task with `ALL_DONE`: always delete temp files, even after a failure.
- An **alert** task with `AT_LEAST_ONE_FAILED`: post to the team's chat channel only when something broke.

```
  load_orders ──┐
                ├──► build_gold (ALL_SUCCESS)
  load_menu ────┘
                └──► alert_team (AT_LEAST_ONE_FAILED)
```

---

## 3. Retries and timeouts

Some failures are **flaky** (a network blip, a busy source database). Retrying fixes those. Others are **real** (a bug, a bad schema). Retrying just wastes time.

From FoodRun's job file:

```yaml
          max_retries: 2
          min_retry_interval_millis: 60000      # wait 1 minute between tries
```

- `max_retries: 2` means up to **3 attempts** in total (1 + 2 retries).
- `min_retry_interval_millis: 60000` waits at least 1 minute before each retry.
- `retry_on_timeout` decides whether a timed-out task is retried (⚠️ VERIFY default).
- `timeout_seconds` stops a task that hangs. Without it, a stuck task can run (and bill) for hours.

**Retries are only safe if the task is idempotent** (lesson 07). FoodRun's bronze task is safe to retry: Auto Loader's checkpoint remembers which files were already committed (lesson 08), so a retry doesn't load them twice. A plain `INSERT INTO ... SELECT` with no memory would **duplicate rows** on retry.

---

## 4. Parameters, dynamic values and task values

### Job and task parameters

FoodRun's bronze notebook reads its catalog from a widget (lesson 08):

```python
dbutils.widgets.text("catalog", "foodrun_dev")
catalog = dbutils.widgets.get("catalog")
```

The job fills it in:

```yaml
          notebook_task:
            notebook_path: ../01_autoloader_bronze.py
            base_parameters:
              catalog: ${var.catalog}
```

`${var.catalog}` is a **bundle variable** (lesson 16), filled in at **deploy** time: `foodrun_dev` for dev, `foodrun_prod` for prod. The same notebook runs in both environments, and you change no code.

### Dynamic value references

Values in `{{ }}` are filled in at **run** time:

| Reference | Value |
|---|---|
| `{{job.id}}` | The job's ID |
| `{{job.run_id}}` | This run's ID |
| `{{job.start_time.iso_date}}` | Run start date (UTC), such as `2026-03-02` |
| `{{job.parameters.<name>}}` | A job-level parameter |
| `{{tasks.<task_name>.values.<key>}}` | A value set by an earlier task |
| `{{tasks.<task_name>.result_state}}` | How an earlier task ended |

Example: pass the run date so a notebook processes "today's" folder:

```yaml
            base_parameters:
              run_date: "{{job.start_time.iso_date}}"
```

A typo like `{{job.strat_time}}` is not always an error. Some mistakes are silently passed through as the literal text. Print your parameters at the top of the notebook.

### Task values: pass a small result to the next task

```python
# In task "bronze_autoloader" (Python notebook):
new_rows = 1013
dbutils.jobs.taskValues.set(key="new_rows", value=new_rows)
```

A later task can receive it as a parameter, `{{tasks.bronze_autoloader.values.new_rows}}`, which the docs recommend, or read it in code:

```python
n = dbutils.jobs.taskValues.get(taskKey="bronze_autoloader", key="new_rows", debugValue=0)
```

The value must be valid JSON and at most **48 KiB**. Task values are for **small signals** (counts, flags, file lists), not data. Data goes in tables.

---

## 5. When does the job start? Schedules and triggers

| Trigger | Starts the job… | FoodRun use |
|---|---|---|
| **Scheduled** | On a cron schedule | Every day at 06:00 India time |
| **File arrival** | When new files land in a UC volume or external location | Run as soon as the partner drops order files |
| **Continuous** | Again right after each run ends | Always-on streaming (Chapter 14) |
| **Manual / API** | When someone clicks *Run now* or calls the API | Testing; or an Airflow DAG starts it (Chapter 16) |

FoodRun's schedule:

```yaml
      schedule:
        quartz_cron_expression: "0 0 6 * * ?"   # 06:00 every day
        timezone_id: Asia/Kolkata
```

Quartz cron has a **seconds** field first: `sec min hour day-of-month month day-of-week`. So `0 0 6 * * ?` means second 0, minute 0, hour 6, every day. (Linux cron has no seconds field, so don't copy-paste between them.)

**File arrival triggers** check about **every minute** (best effort). They need Unity Catalog and `READ` on the location. Without file events enabled on the location, there are limits: about **50 jobs** per workspace on such locations and **10,000 files** in the watched path. Settings like *minimum time between triggers* and *wait after last change* stop the job from firing once per file while a partner uploads 20 files.

---

## 6. Control flow: If/else and For each

**If/else condition task:** compares two values and runs the *true* or *false* branch.

```
bronze_autoloader ──► has_new_rows?  ({{tasks.bronze_autoloader.values.new_rows}} > 0)
                        ├── true  ──► refresh_pipeline
                        └── false ──► (skip; nothing new today)
```

A condition task uses **no cluster** and has **no retries**, because it is just a comparison.

**For each task:** runs one inner task once per item, optionally several at a time.

```
for each city in ["Bangalore", "Chennai", "Hyderabad", "Mumbai"]:
    run notebook load_city(city)          # concurrency: 2
```

Limits to remember:
- A For each **cannot be nested** inside another For each.
- **Repair** cannot re-run single iterations. It re-runs the For each task.

---

## 7. Compute for jobs

| Option | What it is | When |
|---|---|---|
| **Serverless jobs** | Databricks gives compute in seconds; you pick no size | Default choice; Free Edition only has this |
| **Job cluster** | A cluster created for this run, deleted after | Classic workspaces; you need a specific runtime or library |
| **All-purpose cluster** | Your interactive cluster | ❌ Avoid for scheduled jobs: costs more per DBU, shared with humans |

The FoodRun answer from lesson 03 applies here too: three small files a day need **serverless** or a **small single-node job cluster**, never a big always-on cluster.

---

## 8. When things fail: repair runs and notifications

FoodRun's job fails at `refresh_pipeline` after `bronze_autoloader` succeeded. Use **Repair run**:
- It re-runs **only the unsuccessful tasks** and the tasks that depend on them. Bronze is not run again.
- It uses the **current** job settings, so you can fix the bug, then repair.
- It needs a job with **two or more tasks**. For a one-task job, use *Run now*.
- Each re-run task starts **from the beginning**. If it isn't idempotent, you may get duplicates.

**Notifications:** `email_notifications` (`on_start`, `on_success`, `on_failure`, and others) or **system destinations** such as Slack, Teams or a webhook (⚠️ VERIFY current setting names). FoodRun's file leaves the list empty for you to fill in:

```yaml
      email_notifications:
        on_failure: []                          # add your email here
```

You can also alert when a run takes too long (a duration threshold), which catches "stuck" jobs early.

---

## 9. FoodRun's job, line by line

Here is the whole job section of `project/databricks/resources/foodrun.yml`:

```yaml
  jobs:
    foodrun_daily:
      name: foodrun-daily
      schedule:
        quartz_cron_expression: "0 0 6 * * ?"   # 06:00 every day
        timezone_id: Asia/Kolkata
      email_notifications:
        on_failure: []                          # add your email here
      tasks:
        - task_key: bronze_autoloader
          notebook_task:
            notebook_path: ../01_autoloader_bronze.py
            base_parameters:
              catalog: ${var.catalog}
          max_retries: 2
          min_retry_interval_millis: 60000      # wait 1 minute between tries

        - task_key: refresh_pipeline
          depends_on:
            - task_key: bronze_autoloader
          pipeline_task:
            pipeline_id: ${resources.pipelines.foodrun_pipeline.id}
```

| Line | Meaning |
|---|---|
| `foodrun_daily` | The bundle's key for this job; use it in `databricks bundle run foodrun_daily` |
| `name: foodrun-daily` | The name shown in the UI |
| `schedule` | 06:00 Asia/Kolkata every day (paused in dev mode, lesson 16) |
| `task_key` | Unique name of a task inside the job |
| `notebook_path: ../01_...` | Path relative to **this YAML file** |
| `base_parameters` | Fills the notebook's `catalog` widget |
| `max_retries` / `min_retry_interval_millis` | Up to 3 attempts, 1 minute apart |
| `depends_on` | `refresh_pipeline` waits for bronze (default `run_if: ALL_SUCCESS`) |
| `pipeline_id: ${resources...id}` | The ID of the pipeline the **same bundle** creates, filled in at deploy |

No `compute` block is given, so the tasks run on serverless compute (⚠️ VERIFY on your workspace).

**A design question:** bronze runs in a notebook, and the pipeline (lesson 15) *also* reads the landing files into its own `bronze_orders`. In a real project you would pick **one**. The project keeps both so you can compare the "notebook + job" style with the "declarative pipeline" style. Exercise B4 in lesson 18 asks you to choose.

### Try it
1. Add a third task `notify_done` that runs after `refresh_pipeline` **whatever happens**. What `run_if` value do you use?
2. Change the schedule to 05:30 on weekdays only. Write the Quartz expression. (Day-of-week can be `MON-FRI`.)
3. The bronze task sets `new_rows`. Draw (in ASCII) a job that skips the pipeline when `new_rows` is 0.
4. The job failed at `refresh_pipeline` because of a typo in the pipeline code. You fixed it. Which button do you press, and does bronze run again?
5. Why is `max_retries: 2` safe for the Auto Loader task but risky for a task that does `INSERT INTO gold SELECT ...`?

---

## Summary

- A **job** is a graph of **tasks** joined by `depends_on`; **run if** decides whether a task runs (default `ALL_SUCCESS`).
- **Retries** (`max_retries`, `min_retry_interval_millis`) fix flaky failures, but only safely when the task is **idempotent**.
- **Parameters** configure tasks; `{{dynamic values}}` are filled at run time; **task values** pass small results between tasks.
- Start jobs on a **schedule** (Quartz cron, seconds first), on **file arrival**, continuously, or by API.
- **If/else** uses no compute; **For each** can't be nested.
- Use **serverless** or **job clusters**, not all-purpose clusters. **Repair** re-runs only what failed.

**Next:** [15: Lakeflow Declarative Pipelines](15-lakeflow-declarative-pipelines.md)

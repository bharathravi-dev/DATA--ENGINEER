# 05: Sensors and Deferrable Operators

> Pipelines wait: for a partner's file, for an upstream DAG, for a Databricks job to finish. A badly configured waiting task occupies a worker slot for hours. This lab waits for the same file three ways and shows where each one sits while waiting.

## What you'll learn
- Sensor modes: `poke`, `reschedule`, and `deferrable=True`
- The triggerer and why deferrable operators scale
- `timeout`, `soft_fail`, `poke_interval`, exponential backoff
- Common sensors and alternatives (assets, external triggers)

**DAG:** [project/dags/l05_sensors.py](project/dags/l05_sensors.py) · **Lab:** [project/labs/lab_05_sensors.py](project/labs/lab_05_sensors.py) · output [results/labs/lab_05_sensors.txt](project/results/labs/lab_05_sensors.txt)

---

## 1. Lab: 18 seconds in, before the file exists
```
wait_poke          running              <- a worker process sleeping between checks
wait_reschedule    up_for_reschedule    <- no process; the scheduler re-queues it every poke_interval
wait_deferrable    deferred             <- handed to the triggerer (async), no worker process
wait_times_out     skipped              <- timeout 8 s with soft_fail=True: skipped, not failed
-- the file lands --
wait_poke          success  18.2s       (held a slot the whole time)
wait_deferrable    success  20.0s
wait_reschedule    success  0.1s        (duration counts only the last poke)
process            success
```

## 2. Choosing
| Mode | While waiting | Good for |
|---|---|---|
| `poke` (default) | Occupies a worker slot | Very short waits (seconds) |
| `reschedule` | Frees the slot, re-runs the check every `poke_interval` | Minutes to hours, sensors without async support |
| `deferrable=True` | Triggerer awaits an async trigger; thousands of waits in one process | Long waits, many sensors, remote jobs (Databricks, EMR, Glue operators have `deferrable=True`) |

Ten DAGs × 20 poke sensors waiting 3 hours = 200 worker slots blocked: the classic "Airflow is stuck" incident. Default to deferrable where available (`[operators] default_deferrable = true` sets it globally).

## 3. Settings that matter
- `timeout` (seconds): fail (or skip with `soft_fail=True`) after this long. Always set it: the default is 7 days.
- `poke_interval`, `exponential_backoff=True` for reschedule mode.
- `mode="reschedule"` + `max_tries`/retries interact: a reschedule is not a retry.

## 4. Common sensors
`FileSensor`, `S3KeySensor` / `GCSObjectExistenceSensor` / `WasbBlobSensor`, `SqlSensor` (query returns rows), `ExternalTaskSensor` (another DAG's task finished), `HttpSensor`, `DateTimeSensor` / `TimeDeltaSensor`, `PythonSensor` / `@task.sensor`. Often better than sensing: **assets** (lesson 11) or have the upstream system trigger the DAG via the REST API.

## 5. Interview answer
> "Poke sensors hold a worker slot while they sleep, reschedule mode frees it between checks, and deferrable operators hand the wait to the triggerer, which runs thousands of async waits in one process. For long waits I use deferrable operators with a timeout, or replace the sensor with asset-based scheduling or an API trigger from the upstream system."

---

**Next:** [06: The TaskFlow API (`@dag`, `@task`)](06-taskflow-api.md)

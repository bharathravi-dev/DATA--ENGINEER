# More Designs 02: IoT / Time-Series Platform

> "FoodRun's 2,000 dark kitchens have fridge sensors reporting every 10 seconds. Alert when food is at risk and keep history for audits." Time-series designs are about volume per second, retention tiers, late device data and stateful alert rules.

**Lab:** [../project/labs/more_02_iot_time_series.py](../project/labs/more_02_iot_time_series.py) · output [../project/results/more/more_02_iot_time_series.txt](../project/results/more/more_02_iot_time_series.txt)

---

## 1. Clarify
- Devices: 2,000 now, 50,000 in two years (riders' insulated bags?). Reading interval 10 s. Connectivity: devices buffer offline.
- Alert rule: above 5 °C for 10 minutes → page the kitchen within 1 minute. Ignore door-open blips.
- History: food-safety audits need 1 year of minute data; raw data for 30 days for debugging.

## 2. Estimate (lab)
```
720,000 readings/hour = 17,280,000/day (200/s)
raw 10s           0.82 MB  -> 1 year:     7.2 GB
1-min rollup      0.45 MB  -> 1 year:     3.9 GB
1-hour rollup     0.02 MB  -> 1 year:     0.2 GB
```
Sorted, columnar, compressed time series are tiny: about 1 byte per reading here, because values change little. At 50,000 devices it is still under 200 GB a year raw. The hard part is the **write rate and query patterns**, not storage.

## 3. Design
```
devices ─► MQTT broker / IoT hub ─► Kafka (key = sensor_id)
                                       ├─► stream job: per-sensor state, 1-min aggregates, breach rule ─► alerts (pager, app)
                                       ├─► raw sink: Parquet/Delta by day, sorted by sensor, ts (30 days)
                                       └─► rollups: 1-min (1 year), 1-hour (forever) in a lakehouse or time-series DB
dashboards: latest value per sensor (key-value/TSDB), trends from rollups
```
| Store | When |
|---|---|
| Time-series DB (TimescaleDB, InfluxDB, ClickHouse, Azure Data Explorer) | Fast "last N hours for sensor X" queries and dashboards |
| Lakehouse tables (Delta/Iceberg) | Long history, joins with business data, ML |
| Key-value cache | "Current value" tiles for thousands of devices |

## 4. Deep dives
**Late data.**
```
on time: 705,600  late: 14,400
1-min buckets to recompute: 13,658 of 120,000 (11.4%) -> recompute only those buckets (MERGE by sensor_id, minute)
```
2% late readings touch 11% of minute buckets. Use event time, a watermark for the alert stream, and MERGE late readings into rollups by `(sensor_id, minute)` instead of rebuilding the hour.

**Alert rule with state.**
```
sensor 0: from 19:20 for 20 min   ... (6 failing fridges)
6 alerts; sensor 7's 3-minute door-open blip correctly did not alert
```
"10 consecutive minutes above 5 °C" is per-key state (a counter or the start time of the current hot run), the gaps-and-islands pattern in SQL or keyed state in Flink (Ch 35). Alert once per episode, and send a recovery message.

**Device identity and data quality:** device registry (location, kitchen, firmware), clock drift (devices with bad clocks: use arrival time bounds), stuck sensors (same value for hours), out-of-range values.

## 5. Failure, cost, security, monitoring
- Broker and Kafka sized for reconnect storms (all devices flushing buffers after an outage).
- Per-device auth (certificates), firmware updates signed, no shared keys.
- Monitor: devices silent > 5 min, late-data share, alert latency, false-alert rate.

## 6. Pivots
- *"Now 50,000 devices at 1 reading per second."* 50k/s: partition Kafka by sensor, scale the stream job; downsample at the edge; raw retention shorter.
- *"Predict failures before they happen."* Features from rollups (variance, compressor cycles); train offline; score in the stream job.
- *"Auditors want proof the data wasn't changed."* Append-only raw storage with object lock / WORM and checksums.

## Check yourself
1. Why is storage not the bottleneck here?
2. How do you update minute rollups when a device sends 15-minute-old data?
3. Write the state needed for "above 5 °C for 10 minutes".

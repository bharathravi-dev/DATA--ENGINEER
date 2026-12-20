# 02: The Local Stack (Docker Compose)

> Three containers give you a real source database, a real Kafka and real Debezium. Everything else runs in one Python virtualenv. You can tear it all down and rebuild it in a minute, which is exactly what you want while learning.

**Code:** [project/docker-compose.yml](project/docker-compose.yml), [project/infra/up.sh](project/infra/up.sh), [project/connect/](project/connect/).

---

## 1. Start it
```bash
cd project
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt   # Java 17+ for Spark
./infra/up.sh
```
```
installed debezium-connector-postgres 3.7.1.Final
debezium connector: RUNNING RUNNING
SERVICE    STATUS
connect    Up 13 seconds (healthy)
kafka      Up 20 seconds (healthy)
postgres   Up 21 seconds (healthy)
```
`up.sh` downloads the Debezium plugin from Maven Central (once), runs `docker compose up -d --wait`, registers the connector through the Connect REST API, and waits until the connector and its task are `RUNNING`. It's safe to run twice.

## 2. The three services
| Service | Image | Key settings | Why |
|---|---|---|---|
| postgres | `postgres:17` | `wal_level=logical`, `max_replication_slots=4` | Debezium reads the WAL through a replication slot |
| kafka | `apache/kafka:4.1.1` | KRaft (no ZooKeeper), two listeners: `kafka:29092` inside Docker, `localhost:9092` for your laptop | Containers and host tools both connect |
| connect | `apache/kafka:4.1.1` running `connect-distributed.sh` | `plugin.path=/opt/connect/plugins` (Debezium mounted), JSON converters without schemas | The official Kafka image already contains Kafka Connect |

Postgres runs [source/schema.sql](project/source/schema.sql) on first start: tables, `REPLICA IDENTITY FULL`, and the publication `foodrun_pub`.

## 3. The connector config
[connect/foodrun-postgres.json](project/connect/foodrun-postgres.json), the important lines:
| Setting | Value | Meaning |
|---|---|---|
| `plugin.name` | `pgoutput` | Postgres's built-in logical decoding plugin; nothing to install in the DB |
| `slot.name` / `publication.name` | `foodrun_slot` / `foodrun_pub` | Which WAL stream and which tables |
| `snapshot.mode` | `initial` | First start: read existing rows (`op: r`), then stream changes |
| `topic.prefix` | `foodrun` | Topics are `foodrun.public.orders`, etc. |
| `decimal.handling.mode` | `string` | `"561.80"`, not base64 bytes; no float rounding |
| `tombstones.on.delete` | `false` | No null-value message after deletes (we don't use log compaction here) |

## 4. Look inside
```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:29092 --list
curl -s localhost:8083/connectors/foodrun-postgres/status
psql postgresql://foodrun:foodrun@localhost:5433/foodrun -c "SELECT slot_name, active FROM pg_replication_slots"
```
Topics you'll see: `foodrun.public.{customers,orders,restaurants}`, `app.events`, `__debezium-heartbeat.foodrun` and Connect's own `_connect_*` topics.

## 5. Stop and reset
```bash
./infra/down.sh            # stops containers and deletes their volumes (Postgres data, topics)
rm -rf lake warehouse/exports warehouse/foodrun.duckdb   # wipe the lakehouse too, for a clean start
```

## 6. Troubleshooting
| Symptom | Fix |
|---|---|
| Connector `FAILED`, "logical decoding requires wal_level >= logical" | Postgres started without the `command:` flags; `down.sh` then `up.sh` |
| Producer can't reach `localhost:9092` | Another Kafka is using the port, or the advertised listener is wrong |
| Spark can't download packages | First run needs Maven Central; behind a proxy set `JAVA_TOOL_OPTIONS` proxy flags |
| Apple Silicon | All three images are multi-arch; nothing to change |

## Check yourself
1. Why does Kafka need two listeners here?
2. What does `REPLICA IDENTITY FULL` add to update and delete events?
3. Which file would you change to capture a new table?

---

**Next:** [03: Sources and Change Data Capture](03-sources-and-cdc.md)

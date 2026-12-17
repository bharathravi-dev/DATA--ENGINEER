# FoodRun Data Platform: diagrams

Generated from the YAML model by `tools/diagrams.py`. Edit the model, not the diagrams.

## Level 1: system context

```mermaid
flowchart LR
  City_ops(["👤 City ops<br/><small>moves riders between zones</small>"])
  Finance(["👤 Finance<br/><small>monthly close, daily revenue</small>"])
  Data_scientists(["👤 Data scientists<br/><small>ETA and demand models</small>"])
  FoodRun_Data_Platform["FoodRun Data Platform<br/><small>Lakehouse: ingestion, Bronze/Silver/Gold, serving</small>"]
  Orders_DB["Orders DB<br/><small>external</small>"]:::ext
  Rider_app["Rider app<br/><small>external</small>"]:::ext
  Payment_gateway["Payment gateway<br/><small>external</small>"]:::ext
  Orders_DB -->|"order changes (CDC)"| FoodRun_Data_Platform
  Rider_app -->|"pings, shifts"| FoodRun_Data_Platform
  Payment_gateway -->|"daily settlements"| FoodRun_Data_Platform
  FoodRun_Data_Platform -->|"live zone dashboard"| City_ops
  FoodRun_Data_Platform -->|"revenue, reconciliation"| Finance
  FoodRun_Data_Platform -->|"features"| Data_scientists
  classDef ext fill:#eee,stroke:#999,color:#333
```

## Level 2: containers

```mermaid
flowchart LR
  Orders_DB["Orders DB"]:::ext
  Rider_app["Rider app"]:::ext
  Payment_gateway["Payment gateway"]:::ext
  subgraph FoodRun_Data_Platform["FoodRun Data Platform"]
    CDC_connector["CDC connector<br/><small>Debezium on Kafka Connect</small>"]
    Kafka["Kafka<br/><small>3 brokers, 7 days retention</small>"]
    Stream_jobs["Stream jobs<br/><small>Spark Structured Streaming</small>"]
    Lakehouse["Lakehouse<br/><small>Delta tables on object storage</small>"]
    Batch_jobs["Batch jobs<br/><small>dbt + Spark, Airflow</small>"]
    Serving["Serving<br/><small>SQL warehouse + BI</small>"]
  end
  City_ops(["👤 City ops"])
  Finance(["👤 Finance"])
  Data_scientists(["👤 Data scientists"])
  Orders_DB -->|"order rows<br/>WAL / logical replication"| CDC_connector
  CDC_connector -->|"order change events<br/>Kafka, Avro"| Kafka
  Rider_app -->|"GPS pings<br/>HTTPS -> Kafka, JSON"| Kafka
  Kafka -->|"events<br/>Kafka consumer"| Stream_jobs
  Stream_jobs -->|"Bronze/Silver tables<br/>Delta writes"| Lakehouse
  Payment_gateway -->|"settlement files<br/>SFTP -> object storage, CSV"| Lakehouse
  Lakehouse -->|"Silver tables<br/>Delta reads"| Batch_jobs
  Batch_jobs -->|"Gold tables<br/>Delta MERGE"| Lakehouse
  Lakehouse -->|"Gold tables<br/>SQL"| Serving
  Serving -->|"zone dashboard<br/>HTTPS"| City_ops
  Serving -->|"revenue reports<br/>HTTPS"| Finance
  Lakehouse -->|"features<br/>Delta reads"| Data_scientists
  classDef ext fill:#eee,stroke:#999,color:#333
```

## Data flow with classification

Thick arrows carry confidential or restricted data.

```mermaid
flowchart LR
  Orders_DB ==>|"order rows (confidential, 1M rows/day)"| CDC_connector
  CDC_connector ==>|"order change events (confidential, 3M events/day)"| Kafka
  Rider_app ==>|"GPS pings (restricted, 200M events/day)"| Kafka
  Kafka ==>|"events (restricted, 203M events/day)"| Stream_jobs
  Stream_jobs ==>|"Bronze/Silver tables (restricted, 60 GB/day)"| Lakehouse
  Payment_gateway ==>|"settlement files (confidential, 1 file/day)"| Lakehouse
  Lakehouse ==>|"Silver tables (confidential, 60 GB/day)"| Batch_jobs
  Batch_jobs ==>|"Gold tables (confidential, 2 GB/day)"| Lakehouse
  Lakehouse -->|"Gold tables (internal, 2 GB/day)"| Serving
  Serving -->|"zone dashboard (internal, 40 users)"| City_ops
  Serving ==>|"revenue reports (confidential, 6 users)"| Finance
  Lakehouse ==>|"features (confidential, 5 TB/week)"| Data_scientists
```

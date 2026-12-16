# Managed Flink versions (not run here)

These need cloud accounts and were **not executed** in this course's environment. They follow current documentation (December 2026) and mirror the local labs, so you can compare results.

| File | Platform | What it does |
|---|---|---|
| aws_msf/create_application.sh | Amazon Managed Service for Apache Flink (Flink 2.2 runtime) | Packages `aws_msf/app.py` (PyFlink: MSK orders → 5-minute city revenue → MSK, exactly-once) and creates/starts the application with snapshots on |
| aws_msf/app.py | same | The job; reads its config from MSF runtime properties |
| confluent_cloud.sql | Confluent Cloud for Apache Flink | Lab 03/06 queries in Confluent's SQL dialect: topics are tables, `$rowtime`, window TVFs, interval join |
| k8s/flink-deployment.yaml | Flink Kubernetes Operator (any Kubernetes) | Application-mode deployment with checkpoints, savepoint upgrades, HA and the autoscaler |
| k8s/flink-session-job.yaml | same | Submits lab 05's SQL job to a session cluster |

Clean up afterwards: `aws kinesisanalyticsv2 delete-application`, delete the Confluent compute pool, `kubectl delete -f k8s/`.

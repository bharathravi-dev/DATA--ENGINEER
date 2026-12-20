# 13: Exercises

> 22 exercises. Start the emulators (`cd project && ./emulators.sh start`) for the hands-on ones. Solutions in [14-solutions.md](14-solutions.md).

## A. Mapping and choosing (lesson 01)
1. Map this Azure architecture to AWS and GCP: ADF → ADLS Gen2 → Azure Databricks → Synapse → Power BI, with Key Vault and Event Hubs.
2. List three things the emulators in this chapter cannot show you, and how you'd test each on a real cloud.

## B. AWS (lessons 02–05)
3. Design the S3 key layout for FoodRun's clickstream (2 B events/day, queried by date and app version, sometimes by user). What file size do you aim for and how?
4. Write a lifecycle configuration: raw/ to Standard-IA after 30 days, Glacier Deep Archive after 180, delete after 7 years; tmp/ deleted after 3 days; noncurrent versions deleted after 14 days.
5. Write a least-privilege policy for a Glue job that reads `curated/orders/*`, writes `gold/city_revenue/*`, reads and updates the Glue table `foodrun_gold.city_revenue`, and uses KMS key `lake-key`. Check it with `iam_eval.py`.
6. A user with `AdministratorAccess` gets AccessDenied reading `s3://foodrun-lake-prod/raw/x.json`. Give four possible reasons.
7. Athena returns zero rows for `SELECT * FROM curated.orders WHERE order_date='2026-03-15'`, but the files are in S3. Why, and three fixes?
8. Glue job, EMR on EC2, EMR Serverless, or Athena CTAS? Choose for: (a) a 10-minute nightly transform, (b) a 6-hour job on 200 nodes, (c) ad-hoc analysts' SQL, (d) a one-off conversion of 5 TB of JSON to Parquet.
9. In lab 05, which shard does partition key `Hyderabad` land on? Compute it, then verify with the emulator.
10. Your Lambda Kinesis consumer stops making progress and the iterator age keeps growing. What's likely happening, and how do you fix it?

## C. Azure (lessons 06–08)
11. Why does ADLS Gen2 need the hierarchical namespace for Spark? What did lab 06 measure?
12. Replace a Databricks notebook that uses a storage account key with a Unity Catalog setup. List the objects you create and the grants.
13. Extend `pl_copy_city_orders.json` so each city also has a `tier` and only tier-1 cities are copied (If Condition or a filter). Run it with `adf_runner.py` (add what's missing to the interpreter).
14. Write the tumbling window trigger for `pl_copy_city_orders` that backfills from 2026-01-01 daily. What parameter expression gives the window's date?
15. A Contributor on the storage account can't read blobs from the portal with "Microsoft Entra user account" auth. Why?
16. Configure the Chapter 13 Kafka producer for Event Hubs with Entra ID (OAUTHBEARER). Which RBAC role does the producer's identity need?

## D. GCP and common concepts (lessons 09–11)
17. Map lab 05 (Kinesis + Lambda) to GCP. What replaces the shard and the partition key?
18. Your Databricks/EMR cluster in a private subnet can't reach S3/ADLS after you disabled public access. List the network pieces to check.
19. Using lab 11's assumptions, what does the nightly ETL cost with all 20 workers on Spot and the driver on-demand? Why might real savings be lower?
20. Name five tags every resource should carry, and how you would enforce them.

## E. Design
21. Design FoodRun's data platform on your chosen cloud: sources (Postgres app DB, Kafka clickstream, partner files, Salesforce), lake, processing, warehouse, orchestration, catalog and security, networking, cost controls, DR. One page plus a diagram.
22. FoodRun acquires a company on another cloud. Plan sharing data between them for 12 months: options, security, cost (egress), and the end state.

---

**Next:** [14: Solutions](14-solutions.md)

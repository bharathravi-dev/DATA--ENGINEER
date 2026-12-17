# Real-time revenue platform

## Summary
We will build a scalable, real-time revenue platform on Kafka, Spark Structured Streaming and Delta Lake with a medallion architecture, so that finance and everyone else can get accurate numbers fast. The platform will ingest all data from every source using CDC and streaming, land it in Bronze, clean it in Silver, aggregate it in Gold, and serve it with a SQL warehouse. We will also add a feature store, a vector database for future AI use cases, data quality checks, lineage, a catalog, and dashboards for all teams. It will be highly available and secure and will scale to any volume. We think this is the modern way to do data and it will future-proof FoodRun for years. Implementation will start next sprint and go live ASAP once everything is built and tested together.

## Context
Finance currently uses spreadsheets.

## Requirements
- Real-time
- Accurate
- Scalable to any volume

## Options
We will use Kafka + Spark + Delta.

## Architecture
See diagram (to be drawn).

## Rollout
Go live when everything is ready.

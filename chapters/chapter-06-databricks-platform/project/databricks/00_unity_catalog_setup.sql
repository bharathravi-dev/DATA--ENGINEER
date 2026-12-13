-- Databricks notebook source
-- MAGIC %md
-- MAGIC # FoodRun: Unity Catalog setup (lessons 10–12)
-- MAGIC
-- MAGIC ⚠️ NOT RUN YET. Written from the Databricks docs (checked 2026-12-13), not run on a workspace.
-- MAGIC Run it on Databricks Free Edition and fix anything that fails.
-- MAGIC
-- MAGIC Creates: catalog `foodrun_dev`, schemas `raw`, `bronze`, `silver`, `gold`,
-- MAGIC and two volumes for files: `raw.landing` (incoming order files) and `raw.checkpoints`.
-- MAGIC
-- MAGIC ⚠️ VERIFY on Free Edition: that you may create a new catalog. If not, use the
-- MAGIC catalog you are given (often called `workspace`) and change `foodrun_dev` below.

-- COMMAND ----------

CREATE CATALOG IF NOT EXISTS foodrun_dev COMMENT 'FoodRun learning lakehouse (dev)';

-- COMMAND ----------

CREATE SCHEMA IF NOT EXISTS foodrun_dev.raw    COMMENT 'Files exactly as they arrive';
CREATE SCHEMA IF NOT EXISTS foodrun_dev.bronze COMMENT 'Raw data as tables, nothing removed';
CREATE SCHEMA IF NOT EXISTS foodrun_dev.silver COMMENT 'Clean, de-duplicated, joined';
CREATE SCHEMA IF NOT EXISTS foodrun_dev.gold   COMMENT 'Business-ready aggregates';

-- COMMAND ----------

-- Managed volumes: Databricks picks the storage folder for you.
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.landing     COMMENT 'Upload FoodRun order JSON files here';
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.checkpoints COMMENT 'Auto Loader schema + checkpoint folders';
CREATE VOLUME IF NOT EXISTS foodrun_dev.raw.reference   COMMENT 'restaurants.csv';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC Now upload files with the UI: **Catalog → foodrun_dev → raw → landing → Upload to this volume**.
-- MAGIC Make a folder `orders/` and upload the JSON files that `generate_orders.py` made on your laptop.
-- MAGIC Upload `restaurants.csv` to the `reference` volume.
-- MAGIC Then check that the files are there:

-- COMMAND ----------

LIST '/Volumes/foodrun_dev/raw/landing/orders/';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Permissions (lesson 12)
-- MAGIC `analysts` is a group name. ⚠️ VERIFY: Free Edition has no SCIM sync; you may need to
-- MAGIC create the group in the workspace settings first, or skip these GRANTs.

-- COMMAND ----------

GRANT USE CATALOG ON CATALOG foodrun_dev       TO `analysts`;
GRANT USE SCHEMA  ON SCHEMA  foodrun_dev.gold  TO `analysts`;
GRANT SELECT      ON SCHEMA  foodrun_dev.gold  TO `analysts`;

-- COMMAND ----------

SHOW GRANTS ON SCHEMA foodrun_dev.gold;

-- Databricks notebook source
-- MAGIC %md
-- MAGIC # FoodRun bronze with COPY INTO (lesson 07)
-- MAGIC
-- MAGIC ⚠️ NOT RUN YET. Written from the Databricks docs (checked 2026-12-13), not run on a workspace.
-- MAGIC COPY INTO is the SQL-only way to load new files. Run it twice: the second run loads 0 files.

-- COMMAND ----------

-- An empty Delta table with no columns yet. COPY INTO adds the columns (mergeSchema).
CREATE TABLE IF NOT EXISTS foodrun_dev.bronze.orders_copy;

-- COMMAND ----------

COPY INTO foodrun_dev.bronze.orders_copy
FROM '/Volumes/foodrun_dev/raw/landing/orders/'
FILEFORMAT = JSON
FORMAT_OPTIONS ('inferSchema' = 'true', 'mergeSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- COMMAND ----------

-- Run the same COPY INTO again: files already loaded are skipped.
COPY INTO foodrun_dev.bronze.orders_copy
FROM '/Volumes/foodrun_dev/raw/landing/orders/'
FILEFORMAT = JSON
FORMAT_OPTIONS ('inferSchema' = 'true', 'mergeSchema' = 'true')
COPY_OPTIONS ('mergeSchema' = 'true');

-- COMMAND ----------

SELECT count(*) AS rows FROM foodrun_dev.bronze.orders_copy;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC Compare: `read_files()` reads files on the spot, with no memory of what it read before.

-- COMMAND ----------

SELECT * FROM read_files('/Volumes/foodrun_dev/raw/landing/orders/', format => 'json') LIMIT 10;

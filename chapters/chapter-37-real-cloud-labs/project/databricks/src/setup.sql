-- Run once in the SQL editor of your Free Edition workspace before the first deploy.
-- Then upload data/raw/order_events/* and data/raw/restaurants/* into the volume
-- (Catalog Explorer > foodrun > raw > landing > Upload, or `databricks fs cp -r`).
CREATE CATALOG IF NOT EXISTS foodrun;
CREATE SCHEMA  IF NOT EXISTS foodrun.raw;
CREATE SCHEMA  IF NOT EXISTS foodrun.lab;
CREATE VOLUME  IF NOT EXISTS foodrun.raw.landing COMMENT 'FoodRun landing zone';

-- CLI upload, from the project folder:
--   databricks fs cp -r data/raw/order_events dbfs:/Volumes/foodrun/raw/landing/order_events
--   databricks fs cp -r data/raw/restaurants  dbfs:/Volumes/foodrun/raw/landing/restaurants

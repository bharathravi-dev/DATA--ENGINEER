-- Microsoft Fabric Warehouse (free 60-day Fabric trial). Run in the warehouse SQL editor.
-- Loads the Parquet that ADF wrote to the bronze container in ADLS Gen2.
-- NOT RUN here: needs a Fabric trial and the Azure resources from ../terraform.
--
-- The SAS token: create one in the portal (Storage account > Shared access signature) with
-- Read + List on the bronze container only, valid for 1 day. Paste it in the editor, run,
-- and do NOT save it into this file or into Git.

CREATE SCHEMA raw;
GO
CREATE SCHEMA silver;
GO
CREATE SCHEMA gold;
GO

CREATE TABLE raw.order_events (
  event_id      VARCHAR(20)   NOT NULL,
  order_id      VARCHAR(20)   NOT NULL,
  restaurant_id INT,
  rider_id      INT,
  status        VARCHAR(16),
  amount        DECIMAL(10,2),
  event_ts      DATETIME2(0),
  placed_ts     DATETIME2(0),
  delivered_ts  DATETIME2(0)
);

-- Fabric warehouses COPY INTO from Parquet or CSV (not JSON lines): that is why ADF converts.
COPY INTO raw.order_events
FROM 'https://<storage_account>.dfs.core.windows.net/bronze/order_events/*/*.parquet'
WITH (
  FILE_TYPE  = 'PARQUET',
  CREDENTIAL = (IDENTITY = 'Shared Access Signature', SECRET = '<paste SAS here, do not save>')
);

CREATE TABLE raw.restaurants (
  restaurant_id INT NOT NULL,
  name          VARCHAR(100),
  city          VARCHAR(40)
);

COPY INTO raw.restaurants
FROM 'https://<storage_account>.dfs.core.windows.net/landing/restaurants/restaurants.csv'
WITH (
  FILE_TYPE  = 'CSV',
  FIRSTROW   = 2,
  CREDENTIAL = (IDENTITY = 'Shared Access Signature', SECRET = '<paste SAS here, do not save>')
);

-- quick checks: expect 61,679 events and 50 restaurants with the default generator settings
SELECT COUNT(*) AS events, COUNT(DISTINCT order_id) AS orders FROM raw.order_events;
SELECT COUNT(*) AS restaurants FROM raw.restaurants;

-- 08: access control and data protection. Masking/row access policies and tags need Enterprise edition.
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS south_manager;
GRANT ROLE foodrun_analyst TO ROLE south_manager;       -- south_manager inherits analyst's privileges
GRANT ROLE south_manager TO ROLE SYSADMIN;
SHOW GRANTS TO ROLE south_manager;

USE ROLE foodrun_engineer; USE WAREHOUSE wh_transform; USE DATABASE foodrun;
CREATE OR REPLACE TABLE marts.orders_secure (order_id INT, city STRING, phone STRING, amount NUMBER(12,2));
INSERT INTO marts.orders_secure VALUES (1,'Pune','9876543210',450),(2,'Chennai','9123456780',320),(3,'Bengaluru','9988776655',610);

-- Column masking: only engineers see the full phone number
CREATE OR REPLACE MASKING POLICY core.phone_mask AS (val STRING) RETURNS STRING ->
  CASE WHEN IS_ROLE_IN_SESSION('FOODRUN_ENGINEER') THEN val ELSE LEFT(val, 2) || '******' || RIGHT(val, 2) END;
ALTER TABLE marts.orders_secure MODIFY COLUMN phone SET MASKING POLICY core.phone_mask;

-- Row access: a mapping table decides which cities each role sees
CREATE OR REPLACE TABLE core.city_access (role_name STRING, city STRING);
INSERT INTO core.city_access VALUES ('SOUTH_MANAGER','Chennai'),('SOUTH_MANAGER','Bengaluru'),('SOUTH_MANAGER','Hyderabad');
CREATE OR REPLACE ROW ACCESS POLICY core.city_policy AS (c STRING) RETURNS BOOLEAN ->
  CASE WHEN CURRENT_ROLE() IN ('FOODRUN_ENGINEER', 'FOODRUN_ANALYST') THEN TRUE
       ELSE EXISTS (SELECT 1 FROM core.city_access a WHERE a.role_name = CURRENT_ROLE() AND a.city = c) END;
ALTER TABLE marts.orders_secure ADD ROW ACCESS POLICY core.city_policy ON (city);

-- Try it
USE ROLE foodrun_analyst;  SELECT * FROM foodrun.marts.orders_secure;   -- 3 rows, masked phones
USE ROLE south_manager;    SELECT * FROM foodrun.marts.orders_secure;   -- 2 rows, masked phones
USE ROLE foodrun_engineer; SELECT * FROM foodrun.marts.orders_secure;   -- 3 rows, full phones

-- Tag PII so governance can find it
CREATE OR REPLACE TAG core.pii ALLOWED_VALUES 'phone', 'email', 'name';
ALTER TABLE marts.orders_secure MODIFY COLUMN phone SET TAG core.pii = 'phone';
SELECT * FROM TABLE(foodrun.INFORMATION_SCHEMA.TAG_REFERENCES_ALL_COLUMNS('foodrun.marts.orders_secure', 'table'));

# MySQL Commands

> **What it is:** the most popular open-source OLTP database for web applications (along with its fork **MariaDB**). As a data engineer you'll mostly **extract from MySQL**: JDBC batch reads, or CDC from the **binlog** with Debezium / AWS DMS.
> **Cloud versions:** Amazon RDS / Aurora MySQL, Azure Database for MySQL, Google Cloud SQL for MySQL.
> Practice data: [sample-data/mysql.sql](../../../sample-data/mysql.sql)

---

## 1. mysql client

```bash
mysql -h localhost -P 3306 -u root -p              # connect (prompts for the password)
mysql -u root -p practice < script.sql             # run a file
mysql -u root -p -e "SELECT COUNT(*) FROM practice.employees;"
```
| Command | Does |
|---|---|
| `SHOW DATABASES;` | List databases |
| `USE practice;` | Switch database |
| `SHOW TABLES;` | List tables |
| `DESCRIBE employees;` / `DESC employees;` / `SHOW COLUMNS FROM employees;` | Columns |
| `SHOW CREATE TABLE employees\G` | Full DDL (`\G` = vertical output) |
| `SHOW INDEX FROM orders;` | Indexes |
| `SHOW TABLE STATUS;` | Rows, size, engine |
| `SHOW PROCESSLIST;` | Running queries |
| `SHOW VARIABLES LIKE 'version%';` | Server settings |
| `SOURCE file.sql;` | Run a file |
| `exit` / `quit` | Quit |

> In MySQL, **database = schema** (they're synonyms). There's no separate schema level.

---

## 2. Data types
| Type | Notes |
|---|---|
| `INT`, `BIGINT`, `TINYINT` | `TINYINT(1)` is used as a boolean (`BOOL` is an alias) |
| `DECIMAL(p,s)` | Money |
| `VARCHAR(n)`, `TEXT`, `LONGTEXT` | — |
| `DATE`, `DATETIME`, `TIMESTAMP` | `TIMESTAMP` converts to and from UTC using the session time zone, with a range ending in 2038; `DATETIME` stores the value as-is |
| `JSON` | Native JSON with functions |
| `ENUM('a','b')` | Fixed list of values |
| `AUTO_INCREMENT` | Auto ID |

**Storage engines:** **InnoDB** (the default: transactions, row locks, FKs) vs MyISAM (legacy, no transactions). Always use InnoDB.

---

## 3. MySQL-specific SQL

```sql
-- LIMIT with offset (two forms)
SELECT * FROM orders ORDER BY order_date DESC LIMIT 3;
SELECT * FROM orders ORDER BY order_date DESC LIMIT 3 OFFSET 3;
SELECT * FROM orders ORDER BY order_date DESC LIMIT 3, 3;     -- offset 3, count 3 (offset FIRST!)

-- Concatenation: use CONCAT ( || means OR by default! )
SELECT CONCAT(emp_name, ' - ', emp_id) FROM employees;

-- IF, IFNULL
SELECT emp_name, IF(salary > 100000, 'High', 'Normal'), IFNULL(email, 'n/a') FROM employees;

-- Dates
SELECT CURDATE(), NOW(), DATE_ADD(CURDATE(), INTERVAL 7 DAY),
       DATEDIFF('2026-03-01', '2026-01-01'),               -- 59
       DATE_FORMAT(NOW(), '%Y-%m'), STR_TO_DATE('05/01/2026', '%d/%m/%Y'),
       TIMESTAMPDIFF(MONTH, '2026-01-15', '2026-03-20');   -- 2

-- String aggregation
SELECT dept_id, GROUP_CONCAT(emp_name ORDER BY emp_name SEPARATOR ', ') FROM employees GROUP BY dept_id;
-- ⚠️ GROUP_CONCAT truncates at 1024 characters by default: SET SESSION group_concat_max_len = 1000000;

-- Upserts
INSERT INTO products VALUES (2, 'Mouse', 'Electronics', 900) AS new
ON DUPLICATE KEY UPDATE price = new.price;                 -- 8.0.20+ row alias
INSERT IGNORE INTO products VALUES (2, 'Mouse', 'Electronics', 900);   -- skip if it exists
REPLACE INTO products VALUES (2, 'Mouse', 'Electronics', 900);         -- delete + insert

-- UPDATE with JOIN
UPDATE employees e JOIN departments d ON e.dept_id = d.dept_id
SET e.salary = e.salary * 1.05
WHERE d.dept_name = 'HR';

-- DELETE with JOIN
DELETE o FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE c.city = 'Pune';

-- Null-safe equality
SELECT * FROM employees WHERE dept_id <=> NULL;

-- Regex
SELECT emp_name FROM employees WHERE emp_name REGEXP '^[AP]';

-- JSON
SELECT JSON_EXTRACT('{"city":"Pune"}', '$.city'), '{"city":"Pune"}'->>'$.city';
```

### Version matters
| Feature | MySQL version |
|---|---|
| Window functions, CTEs (incl. recursive) | **8.0+** (5.7 has none of these!) |
| `INTERSECT`, `EXCEPT` | 8.0.31+ |
| `FULL OUTER JOIN` | ❌ never (use LEFT UNION RIGHT) |
| `LATERAL` derived tables | 8.0.14+ |
| `EXPLAIN ANALYZE` | 8.0.18+ |
| `CHECK` constraints enforced | 8.0.16+ (silently ignored before!) |

---

## 4. Indexes & performance
```sql
CREATE INDEX idx_orders_customer ON orders (customer_id);
CREATE INDEX idx_cust_date ON orders (customer_id, order_date);
CREATE UNIQUE INDEX idx_email ON employees (email);
CREATE FULLTEXT INDEX idx_ft ON products (product_name);
ALTER TABLE orders DROP INDEX idx_orders_customer;

EXPLAIN SELECT * FROM orders WHERE customer_id = 1;
-- type: ALL (full scan, bad) / index / range / ref / eq_ref / const (best)
-- key: the index used · rows: rows estimated to be examined
EXPLAIN ANALYZE SELECT * FROM orders WHERE customer_id = 1;   -- actual timings
ANALYZE TABLE orders;           -- update statistics
OPTIMIZE TABLE orders;          -- rebuild/defragment
```

---

## 5. Admin
```sql
SHOW PROCESSLIST;                       -- or SHOW FULL PROCESSLIST
KILL QUERY 42;                          -- cancel the query
KILL 42;                                -- kill the connection

-- Table sizes
SELECT table_name, table_rows,
       ROUND((data_length + index_length) / 1024 / 1024, 2) AS size_mb
FROM information_schema.tables
WHERE table_schema = 'practice'
ORDER BY size_mb DESC;

SHOW ENGINE INNODB STATUS\G             -- locks, deadlocks
SELECT @@transaction_isolation;         -- REPEATABLE-READ by default
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,ONLY_FULL_GROUP_BY';   -- safer behaviour
```
**sql_mode matters:** without `STRICT_TRANS_TABLES`, MySQL silently truncates overlong strings and turns bad dates into `0000-00-00`. Without `ONLY_FULL_GROUP_BY`, it allows non-grouped columns in SELECT and returns arbitrary values. Both are enabled by default in 8.0.

---

## 6. Users & permissions
```sql
CREATE USER 'etl_user'@'%' IDENTIFIED BY '********';     -- '%' = from any host
GRANT SELECT ON practice.* TO 'etl_user'@'%';
GRANT SELECT, INSERT, UPDATE ON practice.orders TO 'etl_user'@'%';
GRANT REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO 'cdc_user'@'%';   -- needed for binlog CDC
REVOKE INSERT ON practice.orders FROM 'etl_user'@'%';
SHOW GRANTS FOR 'etl_user'@'%';
DROP USER 'etl_user'@'%';
```

---

## 7. Import / export
```sql
-- Load a CSV (server-side; needs secure_file_priv / local_infile settings)
LOAD DATA LOCAL INFILE '/path/orders.csv'
INTO TABLE orders
FIELDS TERMINATED BY ',' ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

-- Export
SELECT * FROM orders INTO OUTFILE '/var/lib/mysql-files/orders.csv'
FIELDS TERMINATED BY ',' ENCLOSED BY '"' LINES TERMINATED BY '\n';
```
```bash
mysqldump -u root -p practice > practice.sql             # backup
mysqldump -u root -p --no-data practice > schema.sql     # schema only
mysql -u root -p practice_copy < practice.sql            # restore
```

---

## 8. CDC (data engineering)
- MySQL writes every change to the **binary log (binlog)**.
- For CDC: `binlog_format = ROW`, `binlog_row_image = FULL`, plus a user with REPLICATION privileges.
- Tools: **Debezium MySQL connector** → Kafka, **AWS DMS**, Fivetran, Airbyte.
- Check the settings: `SHOW VARIABLES LIKE 'binlog_format'; SHOW BINARY LOGS;`

---

## 9. Gotchas
| Gotcha | Detail |
|---|---|
| Case-insensitive comparisons | Default collation (`utf8mb4_0900_ai_ci`): `'asha' = 'ASHA'` is TRUE; trailing spaces are handled by the collation's pad rules |
| `\|\|` is OR | Use `CONCAT` |
| `LENGTH` = bytes | Use `CHAR_LENGTH` |
| `utf8` ≠ real UTF-8 | `utf8` (utf8mb3) can't store emojis; always use **`utf8mb4`** |
| Table-name case sensitivity | Depends on the OS (`lower_case_table_names`) |
| `LIMIT m, n` | Offset first, count second |
| Zero dates | `0000-00-00` breaks Spark/Java readers (use `zeroDateTimeBehavior=convertToNull` in the JDBC URL) |
| No FULL OUTER JOIN | Use UNION |

**Spark read:** `jdbc:mysql://host:3306/practice`, driver `com.mysql.cj.jdbc.Driver`.

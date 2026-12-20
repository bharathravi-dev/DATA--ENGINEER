# Oracle Database Commands (SQL & PL/SQL)

> **What it is:** the classic enterprise RDBMS, used by banks, telecom, insurance and government. Many data engineering jobs involve **migrating Oracle data to cloud lakehouses** (Databricks / Snowflake), so you need to read Oracle SQL and PL/SQL.
> **Cloud:** Oracle Autonomous Database, OCI, Oracle Database@Azure/AWS/GCP. **Free to practise:** Oracle Live SQL, the `gvenzl/oracle-free` Docker image.
> Practice data: [sample-data/oracle.sql](../../../sample-data/oracle.sql)

---

## 1. Tools & connecting
- **SQL Developer** (GUI), **SQL*Plus** (classic CLI), **SQLcl** (`sql`, the modern CLI), VS Code Oracle extension
```bash
sqlplus practice_user@//localhost:1521/FREEPDB1        # prompts for the password
sql practice_user@//localhost:1521/FREEPDB1            # SQLcl
```
SQL*Plus commands:
| Command | Does |
|---|---|
| `DESC employees` | Describe a table |
| `@script.sql` | Run a file |
| `SET LINESIZE 200` / `SET PAGESIZE 100` | Output formatting |
| `COLUMN emp_name FORMAT A20` | Column width |
| `SET SERVEROUTPUT ON` | Show `DBMS_OUTPUT.PUT_LINE` messages |
| `SPOOL out.txt` … `SPOOL OFF` | Save the output to a file |
| `/` | Run the last statement or PL/SQL block |
| `EXIT` | Quit |

**Architecture terms:** instance (memory + processes) vs database (files). Since 12c: **CDB** (container) and **PDBs** (pluggable databases, which act like separate databases). In Oracle, **a user = a schema**: user `HR` owns schema `HR`.

---

## 2. Data dictionary (how to find things)
```sql
SELECT table_name FROM user_tables;                    -- your tables
SELECT owner, table_name FROM all_tables;              -- tables you can access
SELECT table_name FROM dba_tables;                     -- all tables (DBA only)
SELECT column_name, data_type, nullable FROM user_tab_columns WHERE table_name = 'EMPLOYEES';
SELECT index_name, column_name FROM user_ind_columns WHERE table_name = 'ORDERS';
SELECT constraint_name, constraint_type FROM user_constraints WHERE table_name = 'EMPLOYEES';
SELECT DBMS_METADATA.GET_DDL('TABLE', 'EMPLOYEES') FROM dual;   -- full DDL
SELECT * FROM v$version;
```
⚠️ Names are stored in **UPPERCASE**: `WHERE table_name = 'employees'` finds nothing.

---

## 3. Data types
| Type | Notes |
|---|---|
| `NUMBER(p,s)` | All numbers (`NUMBER(10)` integer, `NUMBER(12,2)` money) |
| `VARCHAR2(n)` | Use this, not VARCHAR; `NVARCHAR2` for Unicode |
| `CHAR(n)` | Fixed length, padded |
| `CLOB`, `BLOB` | Large text/binary |
| ⚠️ `DATE` | **Includes time down to the second** |
| `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE` | Fractional seconds |
| `BOOLEAN` | Only from **23ai**; older versions use `NUMBER(1)` or `CHAR(1)` |
| `JSON` | 21c+ (earlier: CLOB + `IS JSON` check) |
| `GENERATED AS IDENTITY` | 12c+; before that, SEQUENCE + trigger |

---

## 4. Oracle-specific SQL

```sql
-- DUAL: a one-row dummy table (needed before 23ai for SELECTs without a table)
SELECT SYSDATE, USER FROM dual;

-- Top N
SELECT emp_name, salary FROM employees ORDER BY salary DESC FETCH FIRST 3 ROWS ONLY;      -- 12c+
SELECT emp_name, salary FROM employees ORDER BY salary DESC FETCH FIRST 2 ROWS WITH TIES;
SELECT * FROM (SELECT emp_name, salary FROM employees ORDER BY salary DESC) WHERE ROWNUM <= 3;  -- 11g style
-- ⚠️ ROWNUM is assigned BEFORE ORDER BY: "WHERE ROWNUM <= 3 ORDER BY salary" gives 3 random rows, then sorts them

-- NULL functions
SELECT NVL(email, 'n/a'), NVL2(email, 'has email', 'no email'), COALESCE(email, 'n/a') FROM employees;

-- DECODE (an old-style CASE)
SELECT order_id, DECODE(status, 'DELIVERED', 'Done', 'SHIPPED', 'On the way', 'Other') FROM orders;

-- Dates
SELECT SYSDATE, SYSTIMESTAMP, TRUNC(SYSDATE) AS today,
       TRUNC(SYSDATE, 'MM') AS month_start, LAST_DAY(SYSDATE) AS month_end,
       ADD_MONTHS(SYSDATE, 1), SYSDATE + 7, SYSDATE - 1/24 AS one_hour_ago,
       MONTHS_BETWEEN(DATE '2026-03-15', DATE '2026-01-15') AS months,   -- 2
       TO_CHAR(SYSDATE, 'YYYY-MM-DD HH24:MI:SS'), TO_DATE('05/01/2026', 'DD/MM/YYYY'),
       EXTRACT(YEAR FROM SYSDATE)
FROM dual;
-- Date literals: DATE '2026-03-01', TIMESTAMP '2026-03-01 10:00:00'
-- ⚠️ Because DATE has a time part, filter a day with a range: WHERE d >= DATE '2026-03-01' AND d < DATE '2026-03-02'

-- Strings
SELECT emp_name || ' - ' || emp_id, SUBSTR(email, 1, INSTR(email, '@') - 1) AS username,
       REGEXP_SUBSTR(email, '[^@]+', 1, 2) AS domain, INITCAP('asha'), LPAD(emp_id, 6, '0')
FROM employees;

-- Set operator: MINUS (EXCEPT also works in 21c+)
SELECT city FROM customers MINUS SELECT location FROM departments;

-- String aggregation
SELECT dept_id, LISTAGG(emp_name, ', ') WITHIN GROUP (ORDER BY emp_name) AS team FROM employees GROUP BY dept_id;

-- Hierarchical query (Oracle's classic CONNECT BY)
SELECT LEVEL, LPAD(' ', (LEVEL - 1) * 2) || emp_name AS org_chart,
       SYS_CONNECT_BY_PATH(emp_name, ' > ') AS path
FROM employees
START WITH manager_id IS NULL
CONNECT BY PRIOR emp_id = manager_id
ORDER SIBLINGS BY emp_name;

-- Recursive WITH (11gR2+): column list required
WITH org (emp_id, emp_name, lvl) AS (
  SELECT emp_id, emp_name, 1 FROM employees WHERE manager_id IS NULL
  UNION ALL
  SELECT e.emp_id, e.emp_name, o.lvl + 1 FROM employees e JOIN org o ON e.manager_id = o.emp_id
)
SELECT * FROM org;

-- MERGE (note: no AS for aliases, and parentheses around ON)
MERGE INTO customers tgt
USING (SELECT customer_id, city FROM (
         SELECT customer_id, city, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC) rn
         FROM customer_updates) WHERE rn = 1) src
ON (tgt.customer_id = src.customer_id)
WHEN MATCHED THEN UPDATE SET tgt.city = src.city
WHEN NOT MATCHED THEN INSERT (customer_id, city) VALUES (src.customer_id, src.city);
COMMIT;

-- Multi-row insert (before 23ai)
INSERT ALL
  INTO products VALUES (5, 'Monitor', 'Electronics', 15000)
  INTO products VALUES (6, 'Lamp', 'Furniture', 1500)
SELECT 1 FROM dual;

-- Sequences
CREATE SEQUENCE order_seq START WITH 100 INCREMENT BY 1;
SELECT order_seq.NEXTVAL FROM dual;

-- Pseudo-columns
SELECT ROWID, ROWNUM, e.* FROM employees e;      -- ROWID = physical address (fast lookups and dedup)

-- Dedup with ROWID
DELETE FROM customer_updates
WHERE ROWID NOT IN (SELECT MIN(ROWID) FROM customer_updates GROUP BY customer_id, city, updated_at);
```

---

## 5. Transactions: COMMIT is required!
- Oracle does **not** autocommit in SQL*Plus or SQL Developer by default. Uncommitted changes are rolled back when you disconnect.
- **DDL (CREATE/ALTER/DROP/TRUNCATE) commits automatically**, and it also commits your earlier pending DML.
```sql
UPDATE employees SET salary = salary * 1.05 WHERE dept_id = 3;
SAVEPOINT s1;
DELETE FROM orders WHERE status = 'CANCELLED';
ROLLBACK TO s1;
COMMIT;
```
**Flashback** (undo mistakes, if the undo data is still retained):
```sql
SELECT * FROM orders AS OF TIMESTAMP (SYSTIMESTAMP - INTERVAL '10' MINUTE);   -- query the past
FLASHBACK TABLE orders TO TIMESTAMP (SYSTIMESTAMP - INTERVAL '10' MINUTE);    -- needs ROW MOVEMENT enabled
FLASHBACK TABLE orders TO BEFORE DROP;                                        -- restore from the recycle bin
```

---

## 6. PL/SQL basics (you'll see it in legacy ETL)
```sql
SET SERVEROUTPUT ON
DECLARE
  v_count NUMBER;
  v_name  employees.emp_name%TYPE;              -- same type as the column
BEGIN
  SELECT COUNT(*) INTO v_count FROM employees WHERE dept_id = 1;
  DBMS_OUTPUT.PUT_LINE('Engineering headcount: ' || v_count);

  FOR r IN (SELECT emp_name, salary FROM employees WHERE salary > 100000) LOOP
    DBMS_OUTPUT.PUT_LINE(r.emp_name || ' earns ' || r.salary);
  END LOOP;
EXCEPTION
  WHEN NO_DATA_FOUND THEN DBMS_OUTPUT.PUT_LINE('No rows');
  WHEN OTHERS THEN RAISE;
END;
/

CREATE OR REPLACE PROCEDURE raise_salary(p_dept IN NUMBER, p_pct IN NUMBER) AS
BEGIN
  UPDATE employees SET salary = salary * (1 + p_pct / 100) WHERE dept_id = p_dept;
  COMMIT;
END;
/
EXEC raise_salary(3, 5);
```
Packages (`CREATE PACKAGE`) group procedures and functions; triggers (`CREATE TRIGGER … BEFORE INSERT ON … FOR EACH ROW`) are often used for auditing.

---

## 7. Indexes & performance
```sql
CREATE INDEX idx_orders_customer ON orders (customer_id);
CREATE BITMAP INDEX bix_orders_status ON orders (status);      -- low cardinality, read-mostly warehouses
CREATE INDEX idx_emp_upper_name ON employees (UPPER(emp_name)); -- function-based

EXPLAIN PLAN FOR SELECT * FROM orders WHERE customer_id = 1;
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY);
-- TABLE ACCESS FULL = full scan · INDEX RANGE SCAN / UNIQUE SCAN = index

EXEC DBMS_STATS.GATHER_TABLE_STATS(USER, 'ORDERS');

-- Optimizer hints (comments that steer the optimizer)
SELECT /*+ INDEX(o idx_orders_customer) */ * FROM orders o WHERE customer_id = 1;
SELECT /*+ PARALLEL(o 4) */ COUNT(*) FROM orders o;
```
Partitioning: `PARTITION BY RANGE (order_date) INTERVAL (NUMTOYMINTERVAL(1, 'MONTH')) (PARTITION p0 VALUES LESS THAN (DATE '2026-01-01'))`.

---

## 8. Admin & security
```sql
SELECT sid, serial#, username, status, sql_id FROM v$session WHERE username IS NOT NULL;
ALTER SYSTEM KILL SESSION '123,4567' IMMEDIATE;
SELECT segment_name, ROUND(bytes/1024/1024) AS mb FROM user_segments ORDER BY bytes DESC;

CREATE USER etl_user IDENTIFIED BY "********";
GRANT CREATE SESSION TO etl_user;                    -- needed to log in at all
GRANT SELECT ON practice_user.orders TO etl_user;
GRANT SELECT ANY TABLE TO etl_user;                  -- powerful; avoid it
CREATE ROLE reader; GRANT SELECT ON orders TO reader; GRANT reader TO etl_user;
```

---

## 9. Import / export & CDC
| Tool | Use |
|---|---|
| **SQL*Loader** (`sqlldr`) | Bulk-load flat files with a control file |
| **External tables** | Query CSV files as if they were tables |
| **Data Pump** (`expdp` / `impdp`) | Export/import schemas (backup, migration) |
| **GoldenGate** | Oracle's real-time replication / CDC |
| **LogMiner** | Reads the redo logs; used by Debezium's Oracle connector |
| Spark JDBC | `jdbc:oracle:thin:@//host:1521/SERVICE`, driver `oracle.jdbc.OracleDriver`; use `fetchsize` (e.g. 10000) for speed, since Oracle's default fetch size is just 10 rows |

---

## 10. Gotchas (especially when migrating to Spark / Snowflake)
| Gotcha | Detail |
|---|---|
| `''` = NULL | `WHERE col = ''` never matches |
| `DATE` has a time part | Equality filters on dates miss rows |
| `NUMBER` without precision | Spark reads it as `DECIMAL(38,10)`, so cast explicitly (`customSchema` option) |
| UPPERCASE identifiers | Quoted lowercase names (`"emp_name"`) must always be quoted |
| No autocommit | Remember COMMIT |
| DDL auto-commits | Can't roll back DDL |
| ROWNUM before ORDER BY | Use `FETCH FIRST` or a subquery |
| No `AS` for table aliases | `FROM employees e` ✅ · `FROM employees AS e` ❌ |
| `CONCAT` takes 2 arguments | Use `\|\|` |
| VARCHAR2 limit | 4000 bytes by default (32767 with `MAX_STRING_SIZE = EXTENDED`) |

# 07: String, Date, Number & Conversion Functions

## What you'll learn
- String functions (length, substring, trim, replace, split, pad, case, regex) in every major database
- Date and time functions (current date, extract, truncate, add, difference, format, parse)
- Time zones: why data engineers store UTC
- Number functions (ROUND, CEIL, FLOOR, MOD) and the integer-division trap
- Type conversion: CAST, `::`, CONVERT, TRY_CAST and safe casting
- Working with JSON in SQL (a preview)

> This is the topic where databases differ the most. You don't need to memorise every column of these tables. Learn the **PostgreSQL** and **Spark/Databricks** columns well, and know the others exist.

---

## 1. String functions

### 1.1 Core string functions (PostgreSQL examples)
```sql
SELECT emp_name,
       UPPER(emp_name)                 AS upper_name,    -- ASHA
       LOWER(emp_name)                 AS lower_name,    -- asha
       LENGTH(emp_name)                AS name_len,      -- 4
       SUBSTRING(emp_name FROM 1 FOR 3) AS first3,       -- Ash   (or SUBSTRING(emp_name, 1, 3))
       LEFT(emp_name, 2)               AS left2,         -- As
       RIGHT(emp_name, 2)              AS right2,        -- ha
       CONCAT(emp_name, '-', emp_id)   AS code,          -- Asha-101
       emp_name || ' (' || dept_id || ')' AS label,      -- Asha (1)   ⚠️ NULL if dept_id is NULL
       REPLACE(email, '@co.com', '@company.com') AS new_email,
       POSITION('@' IN email)          AS at_pos,        -- 5
       SPLIT_PART(email, '@', 1)       AS username,      -- asha
       LPAD(CAST(emp_id AS TEXT), 6, '0') AS padded_id,  -- 000101
       INITCAP(LOWER(emp_name))        AS proper         -- Asha
FROM employees
WHERE emp_id = 101;
```

### 1.2 TRIM family
```sql
SELECT TRIM('   Pune  ');               -- 'Pune'     (both sides)
SELECT LTRIM('   Pune  ');              -- 'Pune  '
SELECT RTRIM('   Pune  ');              -- '   Pune'
SELECT TRIM(BOTH '-' FROM '--Pune--');  -- 'Pune'     (custom character; ANSI)
```
**Data engineering tip:** always `TRIM` (and often `UPPER`) join keys and codes coming from files or Excel. `'Pune '` ≠ `'Pune'` is one of the most common reasons joins "lose" rows.

### 1.3 String functions across databases
| Task | PostgreSQL | MySQL | SQL Server | Oracle | Spark / Databricks | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| Length (characters) | `LENGTH(s)` | `CHAR_LENGTH(s)` ⚠️ | `LEN(s)` ⚠️ | `LENGTH(s)` | `LENGTH(s)` | `LENGTH(s)` | `LENGTH(s)` |
| Substring | `SUBSTRING(s,1,3)` | `SUBSTRING(s,1,3)` | `SUBSTRING(s,1,3)` | `SUBSTR(s,1,3)` | `SUBSTRING(s,1,3)` | `SUBSTR(s,1,3)` | `SUBSTR(s,1,3)` |
| Concatenate | `\|\|`, `CONCAT` | `CONCAT` ⚠️ | `+`, `CONCAT` | `\|\|`, `CONCAT` (2 args) | `\|\|`, `CONCAT` | `\|\|`, `CONCAT` | `\|\|`, `CONCAT` |
| Concat with separator | `CONCAT_WS(',',a,b)` | `CONCAT_WS` | `CONCAT_WS` (2017+) | — | `CONCAT_WS` | `CONCAT_WS` | — |
| Find position | `POSITION('@' IN s)`, `STRPOS(s,'@')` | `LOCATE('@',s)`, `INSTR(s,'@')` | `CHARINDEX('@',s)` | `INSTR(s,'@')` | `INSTR(s,'@')`, `LOCATE('@',s)` | `POSITION('@',s)`, `CHARINDEX` | `STRPOS(s,'@')`, `INSTR` |
| Split and take part | `SPLIT_PART(s,'@',2)` | `SUBSTRING_INDEX(s,'@',-1)` | `PARSENAME` hack / `STRING_SPLIT` (table) | `REGEXP_SUBSTR(s,'[^@]+',1,2)` | `SPLIT(s,'@')[1]` (0-based), `SPLIT_PART` | `SPLIT_PART(s,'@',2)` | `SPLIT(s,'@')[OFFSET(1)]` |
| Pad left | `LPAD(s,6,'0')` | `LPAD` | `RIGHT('000000'+s,6)` / `FORMAT` | `LPAD` | `LPAD` | `LPAD` | `LPAD` |
| Reverse | `REVERSE` | `REVERSE` | `REVERSE` | `REVERSE` | `REVERSE` | `REVERSE` | `REVERSE` |
| Proper case | `INITCAP` | — | — | `INITCAP` | `INITCAP` | `INITCAP` | `INITCAP` |
| Regex extract | `SUBSTRING(s FROM 'regex')`, `REGEXP_MATCH` | `REGEXP_SUBSTR` | — (2025+) | `REGEXP_SUBSTR` | `REGEXP_EXTRACT(s,'re',1)` | `REGEXP_SUBSTR` | `REGEXP_EXTRACT` |
| Regex replace | `REGEXP_REPLACE` | `REGEXP_REPLACE` | — (2025+) | `REGEXP_REPLACE` | `REGEXP_REPLACE` | `REGEXP_REPLACE` | `REGEXP_REPLACE` |

⚠️ Notes:
- **MySQL `LENGTH()` returns bytes**, not characters. `LENGTH('é') = 2` in UTF-8, so use `CHAR_LENGTH`.
- **SQL Server `LEN()` ignores trailing spaces**: `LEN('ab  ') = 2`. `DATALENGTH` returns bytes.
- **MySQL `||` means OR** (unless `PIPES_AS_CONCAT` is set). Always use `CONCAT` in MySQL.
- **SQL Server `+`** returns NULL if any part is NULL; `CONCAT` treats NULL as empty.
- **Spark arrays are 0-based** (`SPLIT(s,'@')[0]`); `SPLIT_PART` and SQL string positions are 1-based.

### 1.4 Practical example: clean and parse emails
```sql
SELECT emp_name,
       LOWER(TRIM(email))         AS email_clean,
       SPLIT_PART(email, '@', 1)  AS username,
       SPLIT_PART(email, '@', 2)  AS domain,
       CASE WHEN email LIKE '%_@_%._%' THEN 'valid' ELSE 'invalid/missing' END AS email_check
FROM employees;
```

---

## 2. Date & time functions

### 2.1 Current date and time
| Task | PostgreSQL | MySQL | SQL Server | Oracle | Spark | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| Today | `CURRENT_DATE` | `CURDATE()` | `CAST(GETDATE() AS DATE)` | `TRUNC(SYSDATE)` | `CURRENT_DATE()` | `CURRENT_DATE()` | `CURRENT_DATE()` |
| Now (timestamp) | `NOW()`, `CURRENT_TIMESTAMP` | `NOW()` | `GETDATE()`, `SYSDATETIME()` | `SYSTIMESTAMP` | `CURRENT_TIMESTAMP()` | `CURRENT_TIMESTAMP()` | `CURRENT_TIMESTAMP()` |
| Now in UTC | `NOW() AT TIME ZONE 'UTC'` | `UTC_TIMESTAMP()` | `GETUTCDATE()` | `SYS_EXTRACT_UTC(SYSTIMESTAMP)` | `CURRENT_TIMESTAMP()` in a UTC session | `SYSDATE()` (UTC) | `CURRENT_TIMESTAMP()` (always UTC) |

### 2.2 Extract parts of a date
```sql
-- PostgreSQL (EXTRACT is ANSI: works in MySQL, Oracle, Spark, Snowflake, BigQuery too)
SELECT order_date,
       EXTRACT(YEAR FROM order_date)    AS yr,       -- 2026
       EXTRACT(MONTH FROM order_date)   AS mon,      -- 1
       EXTRACT(DAY FROM order_date)     AS dy,       -- 5
       EXTRACT(DOW FROM order_date)     AS weekday,  -- 0 = Sunday … 6 = Saturday (PostgreSQL)
       EXTRACT(QUARTER FROM order_date) AS qtr       -- 1
FROM orders WHERE order_id = 1;
```
| Task | SQL Server | MySQL | Spark | BigQuery |
|---|---|---|---|---|
| Year | `YEAR(d)` / `DATEPART(year, d)` | `YEAR(d)` | `YEAR(d)` | `EXTRACT(YEAR FROM d)` |
| Month | `MONTH(d)` | `MONTH(d)` | `MONTH(d)` | `EXTRACT(MONTH FROM d)` |
| Day of week | `DATEPART(weekday, d)` (1 = Sunday by default) | `DAYOFWEEK(d)` (1 = Sunday) | `DAYOFWEEK(d)` (1 = Sunday) | `EXTRACT(DAYOFWEEK FROM d)` (1 = Sunday) |
| Month name | `DATENAME(month, d)` | `MONTHNAME(d)` | `DATE_FORMAT(d,'MMMM')` | `FORMAT_DATE('%B', d)` |

⚠️ Day-of-week numbering differs (0 vs 1 = Sunday, and ISO uses 1 = Monday). Always check before writing weekend logic.

### 2.3 Truncate to a period (very common in reports)
"Group orders by month":
| Database | First day of the month |
|---|---|
| PostgreSQL, Redshift, Snowflake | `DATE_TRUNC('month', d)` |
| Spark / Databricks | `DATE_TRUNC('MONTH', d)` (returns a timestamp) or `TRUNC(d, 'MM')` (returns a date) |
| BigQuery | `DATE_TRUNC(d, MONTH)` ⚠️ arguments reversed |
| Oracle | `TRUNC(d, 'MM')` |
| SQL Server 2022+ | `DATETRUNC(month, d)` · older: `DATEFROMPARTS(YEAR(d), MONTH(d), 1)` |
| MySQL | `DATE_FORMAT(d, '%Y-%m-01')` (string) or `DATE_SUB(d, INTERVAL DAY(d)-1 DAY)` |

```sql
-- PostgreSQL: revenue per month
SELECT DATE_TRUNC('month', order_date)::date AS month, SUM(amount) AS revenue
FROM orders
GROUP BY 1
ORDER BY 1;
```
| month | revenue |
|---|---|
| 2026-01-01 | 61600 |
| 2026-02-01 | 38000 |
| 2026-03-01 | 80600 |

### 2.4 Add / subtract time
| Task | PostgreSQL | MySQL | SQL Server | Oracle | Spark | Snowflake | BigQuery |
|---|---|---|---|---|---|---|---|
| +7 days | `d + INTERVAL '7 days'` or `d + 7` | `DATE_ADD(d, INTERVAL 7 DAY)` | `DATEADD(day, 7, d)` | `d + 7` | `DATE_ADD(d, 7)` | `DATEADD(day, 7, d)` | `DATE_ADD(d, INTERVAL 7 DAY)` |
| +1 month | `d + INTERVAL '1 month'` | `DATE_ADD(d, INTERVAL 1 MONTH)` | `DATEADD(month, 1, d)` | `ADD_MONTHS(d, 1)` | `ADD_MONTHS(d, 1)` | `DATEADD(month, 1, d)` | `DATE_ADD(d, INTERVAL 1 MONTH)` |
| Last day of month | `(DATE_TRUNC('month', d) + INTERVAL '1 month - 1 day')::date` | `LAST_DAY(d)` | `EOMONTH(d)` | `LAST_DAY(d)` | `LAST_DAY(d)` | `LAST_DAY(d)` | `LAST_DAY(d)` |

### 2.5 Difference between dates
| Database | Days between d1 and d2 | Months between |
|---|---|---|
| PostgreSQL | `d2 - d1` (dates → integer) · `AGE(d2, d1)` → interval | `EXTRACT(YEAR FROM AGE(d2,d1))*12 + EXTRACT(MONTH FROM AGE(d2,d1))` |
| MySQL | `DATEDIFF(d2, d1)` | `TIMESTAMPDIFF(MONTH, d1, d2)` |
| SQL Server | `DATEDIFF(day, d1, d2)` | `DATEDIFF(month, d1, d2)` ⚠️ counts boundaries crossed |
| Oracle | `d2 - d1` | `MONTHS_BETWEEN(d2, d1)` |
| Spark | `DATEDIFF(d2, d1)` | `MONTHS_BETWEEN(d2, d1)` |
| Snowflake, Redshift | `DATEDIFF(day, d1, d2)` | `DATEDIFF(month, d1, d2)` |
| BigQuery | `DATE_DIFF(d2, d1, DAY)` | `DATE_DIFF(d2, d1, MONTH)` |

⚠️ **The argument order is a trap:** MySQL / Spark use `DATEDIFF(end, start)`, while SQL Server / Snowflake use `DATEDIFF(unit, start, end)`.
⚠️ `DATEDIFF(month, '2026-01-31', '2026-02-01')` returns **1** in SQL Server and Snowflake (one month boundary crossed), even though only 1 day has passed.

```sql
-- PostgreSQL: tenure in days and full years
SELECT emp_name, hire_date,
       DATE '2026-11-29' - hire_date                    AS days_employed,
       EXTRACT(YEAR FROM AGE(DATE '2026-11-29', hire_date)) AS years_employed
FROM employees
ORDER BY hire_date
LIMIT 3;
```
| emp_name | hire_date | days_employed | years_employed |
|---|---|---|---|
| Asha | 2018-03-15 | 3181 | 8 |
| Ravi | 2019-07-01 | 2708 | 7 |
| Priya | 2019-11-05 | 2581 | 7 |

### 2.6 Format dates as text, and parse text into dates
| Task | PostgreSQL / Oracle / Snowflake | MySQL | SQL Server | Spark | BigQuery |
|---|---|---|---|---|---|
| Date → 'YYYY-MM' | `TO_CHAR(d, 'YYYY-MM')` | `DATE_FORMAT(d, '%Y-%m')` | `FORMAT(d, 'yyyy-MM')` | `DATE_FORMAT(d, 'yyyy-MM')` | `FORMAT_DATE('%Y-%m', d)` |
| '05/01/2026' → date | `TO_DATE('05/01/2026', 'DD/MM/YYYY')` | `STR_TO_DATE('05/01/2026', '%d/%m/%Y')` | `CONVERT(DATE, '05/01/2026', 103)` | `TO_DATE('05/01/2026', 'dd/MM/yyyy')` | `PARSE_DATE('%d/%m/%Y', '05/01/2026')` |
| String → timestamp | `TO_TIMESTAMP(s, 'YYYY-MM-DD HH24:MI:SS')` | `STR_TO_DATE(s, '%Y-%m-%d %H:%i:%s')` | `CONVERT(DATETIME2, s, 120)` | `TO_TIMESTAMP(s, 'yyyy-MM-dd HH:mm:ss')` | `PARSE_DATETIME('%Y-%m-%d %H:%M:%S', s)` |
| Unix epoch → timestamp | `TO_TIMESTAMP(1767225600)` | `FROM_UNIXTIME(1767225600)` | `DATEADD(second, 1767225600, '1970-01-01')` | `FROM_UNIXTIME(1767225600)` / `TIMESTAMP_SECONDS` | `TIMESTAMP_SECONDS(1767225600)` |

⚠️ **Format codes differ:** PostgreSQL and Oracle use `MM` = month and `MI` = minute. Spark (Java style) uses `MM` = month and `mm` = minute. MySQL uses `%m` = month and `%i` = minute. Mixing these up is a classic bug: `yyyy-mm-dd` in Spark means year-**minute**-day.

### 2.7 Time zones
- **Store event times in UTC**; convert to local time only for display.
- India is UTC+05:30. A pipeline that runs "daily at midnight IST" cuts the day at 18:30 UTC.
- Daylight saving time (in the US and Europe) makes some days 23 or 25 hours long.

| Database | Convert UTC → India time |
|---|---|
| PostgreSQL | `ts AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata'` |
| MySQL | `CONVERT_TZ(ts, '+00:00', '+05:30')` |
| SQL Server | `ts AT TIME ZONE 'UTC' AT TIME ZONE 'India Standard Time'` |
| Oracle | `FROM_TZ(ts, 'UTC') AT TIME ZONE 'Asia/Kolkata'` |
| Spark | `FROM_UTC_TIMESTAMP(ts, 'Asia/Kolkata')` |
| Snowflake | `CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', ts)` |
| BigQuery | `DATETIME(ts, 'Asia/Kolkata')` |

---

## 3. Number functions

```sql
SELECT ROUND(97777.7777, 2),   -- 97777.78
       ROUND(97777.7777, -3),  -- 98000   (negative = round to thousands)
       CEIL(4.1),              -- 5       (CEILING in SQL Server)
       FLOOR(4.9),             -- 4
       TRUNC(4.987, 1),        -- 4.9     (TRUNCATE in MySQL; ROUND(x,1,1) in SQL Server)
       ABS(-5),                -- 5
       MOD(10, 3),             -- 1       (% in SQL Server/MySQL/Spark/Snowflake)
       POWER(2, 10),           -- 1024
       SQRT(16);               -- 4
```

### ⚠️ The integer-division trap
| Database | `5 / 2` | How to get 2.5 |
|---|---|---|
| PostgreSQL, SQL Server, Redshift, SQLite | **2** | `5 / 2.0`, `5 * 1.0 / 2`, `CAST(5 AS DECIMAL) / 2` |
| MySQL | 2.5000 | (`5 DIV 2` gives integer division) |
| Oracle | 2.5 | — |
| Spark / Databricks | 2.5 | (`5 DIV 2` gives integer division) |
| Snowflake | 2.500000 | — |
| BigQuery | 2.5 | (`DIV(5, 2)` gives integer division) |

**Always write percentages as `100.0 * part / total`** so they work in every database.

### Divide-by-zero
- PostgreSQL, SQL Server, Oracle, Snowflake → **error**
- MySQL, Spark (non-ANSI mode) → NULL
- Safe everywhere: `a / NULLIF(b, 0)`. BigQuery also has `SAFE_DIVIDE(a, b)`, and Snowflake has `DIV0(a, b)` / `DIV0NULL`.

---

## 4. Type conversion (casting)

```sql
SELECT CAST('123' AS INT),              -- ANSI: works everywhere
       CAST(salary AS DECIMAL(12,2)),
       CAST(hire_date AS VARCHAR(10)),
       '2026-01-05'::date                -- PostgreSQL / Redshift / Snowflake / Databricks shorthand
FROM employees LIMIT 1;
```

| Database | Cast | Safe cast (NULL instead of an error on bad data) |
|---|---|---|
| PostgreSQL | `CAST(x AS INT)`, `x::int` | none built in (use a CASE + regex check) |
| MySQL | `CAST(x AS SIGNED)`, `CONVERT(x, SIGNED)` | (bad strings become 0 with a warning ⚠️) |
| SQL Server | `CAST`, `CONVERT(INT, x)` | `TRY_CAST(x AS INT)`, `TRY_CONVERT` |
| Oracle | `CAST`, `TO_NUMBER`, `TO_CHAR`, `TO_DATE` | `CAST(x AS NUMBER DEFAULT NULL ON CONVERSION ERROR)` (12.2+) |
| Spark / Databricks | `CAST`, `x::int` | `TRY_CAST(x AS INT)` (in ANSI mode, CAST raises errors) |
| Snowflake | `CAST`, `x::int`, `TO_NUMBER` | `TRY_CAST`, `TRY_TO_NUMBER`, `TRY_TO_DATE` |
| BigQuery | `CAST(x AS INT64)` | `SAFE_CAST(x AS INT64)` |

**Why safe casting matters in pipelines:** one bad value (`'12a'`) in a billion-row file can fail the whole job. Use `TRY_CAST`, route the NULL results to a **quarantine table**, and keep the job running.
```sql
-- Find the bad rows before loading (Spark / Snowflake / SQL Server)
SELECT raw_amount FROM staging WHERE raw_amount IS NOT NULL AND TRY_CAST(raw_amount AS INT) IS NULL;
```

---

## 5. JSON in SQL (preview)

Semi-structured data is everywhere in data engineering (API responses, Kafka events). Spark JSON handling is covered in the course; here's how databases read a field:

| Database | Get `customer.city` from a JSON column `payload` |
|---|---|
| PostgreSQL | `payload->'customer'->>'city'` (`->` returns JSON, `->>` returns text) |
| MySQL | `payload->>'$.customer.city'` or `JSON_UNQUOTE(JSON_EXTRACT(payload, '$.customer.city'))` |
| SQL Server | `JSON_VALUE(payload, '$.customer.city')` |
| Oracle | `JSON_VALUE(payload, '$.customer.city')` |
| Spark / Databricks | `payload:customer.city` (string column) or `GET_JSON_OBJECT(payload, '$.customer.city')`, `FROM_JSON(...)` |
| Snowflake | `payload:customer.city::string` (VARIANT column) |
| BigQuery | `JSON_VALUE(payload, '$.customer.city')` |

---

## Common mistakes
1. `DATEDIFF` argument order across databases
2. Wrong date format codes (`mm` vs `MM`)
3. Integer division in ratios
4. Comparing a DATE column to a TIMESTAMP string with `=` (misses the time part)
5. Not trimming string keys before joins
6. `LENGTH` in MySQL returns bytes
7. Functions on indexed or partition columns in WHERE (`WHERE YEAR(order_date) = 2026`) block index use and partition pruning. Use ranges ([14](14-indexes-and-performance.md)).

## Interview questions
1. How do you get the first day of the month in PostgreSQL, SQL Server and Spark?
2. What's the difference between `CAST` and `TRY_CAST`?
3. What does `SELECT 5/2` return in PostgreSQL? In MySQL?
4. How do you calculate a customer's age from date of birth?
5. Why store timestamps in UTC?
6. How would you extract the domain from an email in SQL?

## Try it yourself (answers in [17-solutions.md](17-solutions.md#07-string-date-functions))
1. Show each employee's name in uppercase with the length of the name, longest first.
2. Show the email domain counts (how many employees per domain).
3. For each order, show the day name (Monday, Tuesday…) and whether it was a weekend.
4. Show how many days each customer waited between signup and their first order.
5. Show orders placed in the last 30 days of the data (relative to the latest order date).

**Next:** [08-joins.md](08-joins.md)

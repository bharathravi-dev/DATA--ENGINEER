# 12: Permissions, row filters, masks and lineage

> Governance means answering three questions: **who can see what, who did what, and where did this number come from?** Unity Catalog answers them with **grants** (who can see), **row filters and column masks** (which rows and values they see), and **audit logs and lineage** (what happened and where data came from). This lesson uses FoodRun's analysts as the example.

## What you'll learn
- Principals: users, groups and service principals
- `GRANT` and `REVOKE`, the common privileges, and how they flow down the hierarchy
- Ownership
- **Row filters**: city managers see only their city
- **Column masks**: hide customer phone numbers from most people
- **Lineage** and **audit** with system tables

> Read-along with ⚠️ VERIFY marks: the GRANTs are in the project's setup notebook but have not been run, and Free Edition may not let you create groups.

---

## 1. Who: principals

| Principal | What it is | FoodRun example |
|---|---|---|
| **User** | A person, by email | an analyst |
| **Group** | A set of users (and groups) | `analysts`, `data_engineers`, `city_managers_mumbai` |
| **Service principal** | An identity for a program, not a person | the identity the nightly job runs as |

**Grant to groups, not people.** When someone joins or leaves, you change the group, not 40 grants. In companies, groups come from the identity provider (Okta, Entra ID) through **SCIM** sync; Free Edition has no SCIM.

**Run production jobs as a service principal**, so jobs don't break when the person who built them leaves.

---

## 2. What: privileges and GRANT

From the project's setup notebook (⚠️ NOT RUN YET):

```sql
GRANT USE CATALOG ON CATALOG foodrun_dev      TO `analysts`;
GRANT USE SCHEMA  ON SCHEMA  foodrun_dev.gold TO `analysts`;
GRANT SELECT      ON SCHEMA  foodrun_dev.gold TO `analysts`;

SHOW GRANTS ON SCHEMA foodrun_dev.gold;
```

To read `foodrun_dev.gold.daily_city_revenue`, an analyst needs **all three**:

```
USE CATALOG on foodrun_dev      "may enter the building"
USE SCHEMA  on gold             "may enter the floor"
SELECT      on the table        "may read the book"
```

Miss any one and they get a permission error. This is the most common UC support question.

The privileges you'll use most:

| Privilege | On | Allows |
|---|---|---|
| `USE CATALOG` / `USE SCHEMA` | catalog / schema | Passing through to the objects inside |
| `BROWSE` | catalog | Seeing that objects exist (names, metadata) without reading data |
| `SELECT` | table, view, or schema/catalog (applies to all inside) | Reading data |
| `MODIFY` | table | Insert, update, delete |
| `CREATE TABLE`, `CREATE VOLUME` | schema | Creating objects |
| `READ VOLUME` / `WRITE VOLUME` | volume | Reading / writing files |
| `READ FILES`, `CREATE EXTERNAL TABLE` | external location | Using a storage path (lesson 11) |
| `EXECUTE` | function | Calling a function |
| `ALL PRIVILEGES` | anything | Everything except ownership-only actions |

### Privileges flow down

A grant on a catalog or schema applies to **everything inside it, including objects created later**. `GRANT SELECT ON SCHEMA gold` means new gold tables are readable by analysts the moment they are created. That's why the project grants on the schema, not on each table.

```sql
REVOKE SELECT ON SCHEMA foodrun_dev.gold FROM `analysts`;
```

### Ownership

Every object has one **owner** (a user, group or service principal), by default whoever created it. The owner can grant, alter and drop it. For production, make a **group** the owner so it doesn't depend on one person:

```sql
ALTER SCHEMA foodrun_dev.gold OWNER TO `data_engineers`;
```

---

## 3. Row filters: each manager sees only their city

FoodRun's Mumbai manager should see Mumbai rows in `silver.orders`, nobody else's. A **row filter** is a SQL function that returns true for the rows a user may see. UC adds it to **every** query on the table.

```sql
-- 1. The rule, as a function
CREATE FUNCTION foodrun_dev.silver.city_filter(city STRING)
RETURN is_account_group_member('data_engineers')                -- engineers see all rows
    OR (city = 'Mumbai'    AND is_account_group_member('city_managers_mumbai'))
    OR (city = 'Bangalore' AND is_account_group_member('city_managers_bangalore'));

-- 2. Attach it to the table, on the city column
ALTER TABLE foodrun_dev.silver.orders SET ROW FILTER foodrun_dev.silver.city_filter ON (city);

-- To remove it:
ALTER TABLE foodrun_dev.silver.orders DROP ROW FILTER;
```

Now `SELECT count(*) FROM silver.orders` gives the whole count for an engineer, only the Mumbai count for the Mumbai manager, and **0** for anyone else. Nobody has to remember to add a `WHERE`.

For many cities, use a **mapping table** (`user_group`, `city`) and look it up inside the function instead of one line per city.

---

## 4. Column masks: hide phone numbers

A **column mask** is a function that decides what value a user sees in one column.

```sql
CREATE FUNCTION foodrun_dev.silver.mask_phone(phone STRING)
RETURN CASE
  WHEN is_account_group_member('support_team') THEN phone          -- support needs it
  ELSE concat('******', right(phone, 4))                           -- everyone else: ******3210
END;

ALTER TABLE foodrun_dev.silver.customers ALTER COLUMN phone SET MASK foodrun_dev.silver.mask_phone;
-- remove: ALTER TABLE ... ALTER COLUMN phone DROP MASK;
```

| Tool | Hides | Example |
|---|---|---|
| Not granting `SELECT` | The whole table | Interns can't see `silver.customers` at all |
| Row filter | Some **rows** | City managers see their city |
| Column mask | Some **values** | Phone numbers shown as `******3210` |
| A view | Anything you write in SQL | `gold.v_orders_no_pii` without customer columns |

Things to know (⚠️ VERIFY for your runtime): row filters and masks need compute that supports them (standard access mode or serverless; lesson 03), and they can slow queries if the function is heavy. Databricks also offers **ABAC** policies driven by **tags** (tag a column `pii`, mask everything tagged `pii`), which scale better than one function per table (⚠️ VERIFY availability).

---

## 5. Lineage and audit

UC records, automatically, **which tables and columns each table was built from**, and **who did what**. No setup.

**Lineage** answers "the gold revenue number looks wrong; where did it come from?" and "if I change `bronze.orders`, what breaks?"

In Catalog Explorer, open a table → **Lineage** tab: a graph of upstream and downstream tables, notebooks, jobs and dashboards. You can also query it:

```sql
-- What was gold.daily_city_revenue built from?
SELECT DISTINCT source_table_full_name, entity_type, event_time
FROM   system.access.table_lineage
WHERE  target_table_full_name = 'foodrun_dev.gold.daily_city_revenue'
ORDER  BY event_time DESC;
```

Expected for FoodRun: `silver.orders` ← `bronze.orders` + `restaurants`. (Column-level lineage is in `system.access.column_lineage`.)

**Audit** answers "who read `silver.customers` last week?":

```sql
SELECT event_time, user_identity.email, action_name, request_params
FROM   system.access.audit
WHERE  service_name = 'unityCatalog'
  AND  event_date >= current_date() - 7
LIMIT 100;                                   -- ⚠️ VERIFY column names on your workspace
```

**System tables** live in the `system` catalog. Useful ones:

| Table | Answers |
|---|---|
| `system.access.audit` | Who did what, when |
| `system.access.table_lineage`, `column_lineage` | Where data came from and goes |
| `system.billing.usage` | What used how many DBUs (cost; Chapter 27) |
| `system.lakeflow.*` | Job and pipeline runs (⚠️ VERIFY schema name) |
| `system.query.history` | SQL queries run on warehouses (⚠️ VERIFY) |

An admin must enable access to some system schemas, and on Free Edition some may be missing (⚠️ VERIFY).

### Try it
1. Write the three GRANTs a new `finance` group needs to read every table in `foodrun_dev.gold`.
2. An analyst says "I have `SELECT` on `gold.daily_city_revenue` but I get a permission error." What two things do you check?
3. Write a row filter so `city_managers_chennai` sees only Chennai. Using the real gold numbers in lesson 17, how many delivered orders would the Chennai manager count on 2026-03-01?
4. If your workspace has system tables, query `system.access.table_lineage` after running the project. Does it show the chain you expect?

---

## Summary

- Grant to **groups**; run jobs as **service principals**.
- Reading a table needs `USE CATALOG` + `USE SCHEMA` + `SELECT`; grants on a catalog or schema flow down to everything inside, including future objects.
- Give ownership of production objects to a group.
- **Row filters** hide rows, **column masks** hide values; both are SQL functions using `is_account_group_member()`.
- **Lineage** and **audit** are automatic; query them in `system.access.*`.

**Next:** [13: Cloud integration and secrets](13-cloud-integration-and-secrets.md)

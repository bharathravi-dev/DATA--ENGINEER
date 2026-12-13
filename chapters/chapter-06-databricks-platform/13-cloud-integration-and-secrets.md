# 13: Cloud integration and secrets

> Databricks does not keep your data. Your data sits in **your cloud account**: S3 on AWS, ADLS on Azure, GCS on Google Cloud. Databricks needs permission to read it, and your code needs passwords for other systems such as the FoodRun Postgres database. This lesson covers **how Databricks gets into your cloud storage** and **how to keep passwords out of your code**.

## What you'll learn
- The cloud identity behind a storage credential: IAM role, managed identity or service account
- Why you should never put access keys in a notebook
- **Secret scopes**, `dbutils.secrets.get`, and why printed secrets show `[REDACTED]`
- The Databricks CLI commands for secrets
- Service principals for jobs, and a short look at networking

> Read-along: none of this was run. Free Edition is serverless only and reaches only trusted internet domains, so you cannot connect your own S3 bucket from it. The commands are checked against the Databricks docs (2026-12-13).

---

## 1. The problem: two kinds of "keys"

FoodRun's nightly job needs two things it cannot get without permission:

| Needs | Example | Right tool |
|---|---|---|
| Read and write **cloud storage** | `s3://foodrun-payments/` | A **storage credential** that wraps a cloud identity (lesson 11) |
| Log in to **another system** | Postgres password, an API token | A **secret** in a **secret scope** |

The wrong answer for both is the same, and many old tutorials show it:

```python
# ❌ NEVER do this
spark.conf.set("fs.s3a.access.key", "AKIA...")
spark.conf.set("fs.s3a.secret.key", "wJalr...")
password = "foodrun123"
```

Problems:
- Anyone who can read the notebook can read the key.
- Notebooks go into Git (lesson 05), so the key ends up in Git history **forever**.
- When the key is rotated, every notebook breaks.

---

## 2. Cloud storage: the identity behind a storage credential

In lesson 11 you created a **storage credential** and an **external location**. Here is what the storage credential actually holds on each cloud:

| Cloud | Identity inside the storage credential | You set it up in |
|---|---|---|
| AWS | An **IAM role** that Databricks is allowed to assume | AWS IAM |
| Azure | A **managed identity** (through an *Access Connector for Azure Databricks*) | Azure portal |
| Google Cloud | A **Google service account** | GCP IAM |

**Analogy:** the storage credential is a **staff ID card** that the cloud issued to Databricks. Unity Catalog keeps the card. When a user with `READ FILES` on the external location asks for a file, Unity Catalog uses the card on their behalf. **The user never sees the card**, so there is no key to leak.

```
analyst ──SELECT──► Unity Catalog ──checks grants──► uses storage credential ──► S3 / ADLS / GCS
                     (never hands the key to the analyst)
```

The setup is a one-time job for a cloud admin and a Databricks admin. A data engineer usually just asks for an external location and gets `READ FILES` or `CREATE EXTERNAL TABLE` on it.

> Old method you will see in older code: **mounts** (`dbutils.fs.mount`) with keys or **credential passthrough**. Both are legacy. Use Unity Catalog external locations and volumes (lessons 04 and 11).

---

## 3. Secrets: passwords for other systems

A **secret scope** is a named, locked box of key–value pairs. FoodRun keeps its Postgres login in a scope called `foodrun`:

```
scope: foodrun
 ├── pg_user      = etl_reader
 └── pg_password  = ••••••••
```

There are two kinds of scope:

| Kind | Where the values live | Notes |
|---|---|---|
| **Databricks-backed** | Encrypted inside Databricks | The usual choice; you write secrets with the CLI or API |
| **Azure Key Vault-backed** | In your Azure Key Vault | **Read-only** from Databricks; you manage values in Key Vault |

Limits from the docs:
- A scope holds up to **1,000 secrets**.
- Each value can be up to **128 KB**.
- A workspace can have up to **100 scopes** (⚠️ VERIFY: we read this once on the secret scopes page, but a second check on 2026-12-13 did not find it there).

### Reading a secret in a notebook

This is the same pattern lesson 09 used for JDBC:

```python
user     = dbutils.secrets.get(scope="foodrun", key="pg_user")
password = dbutils.secrets.get(scope="foodrun", key="pg_password")

print(password)        # prints: [REDACTED]

df = (spark.read.format("jdbc")
      .option("url", "jdbc:postgresql://pg.foodrun.internal:5432/foodrun")
      .option("dbtable", "public.customers")
      .option("user", user)
      .option("password", password)
      .load())
```

**Why `[REDACTED]`?** Databricks replaces secret values with `[REDACTED]` when they are displayed in notebook output. This is a safety net, **not a lock**:
- It only hides the **exact** value. If you print `password[::-1]` (reversed) or split it into letters, the real characters show. Don't.
- The **CLI and REST API** return the real value to someone allowed to read it. Redaction is only for notebook output.

So the real protection is **who can read the scope** (section 4), not the redaction.

---

## 4. The Databricks CLI for secrets

You create scopes and put secrets from your laptop with the Databricks CLI (installed in lesson 16). The command names are from the CLI reference:

```bash
# 1. Create the scope (Databricks-backed)
databricks secrets create-scope foodrun

# 2. Put a secret. With no value flag, the CLI prompts you, so the
#    password never lands in your shell history.
databricks secrets put-secret foodrun pg_password

#    or, for scripts (careful: this goes into shell history):
databricks secrets put-secret foodrun pg_user --string-value etl_reader

# 3. Look around (lists names only, never values)
databricks secrets list-scopes
databricks secrets list-secrets foodrun

# 4. Let a group read the scope
databricks secrets put-acl foodrun data_engineers READ
databricks secrets list-acls foodrun
```

Scope permissions are `READ`, `WRITE` and `MANAGE`.

| Who | Permission on scope `foodrun` | Why |
|---|---|---|
| `data_engineers` group | `READ` | Their notebooks can call `dbutils.secrets.get` |
| The nightly job's service principal | `READ` | The scheduled job reads the password |
| Platform admins | `MANAGE` | Rotate passwords, change ACLs |
| `analysts` | none | They query gold tables; they never need the Postgres password |

**Rotating a password:** run `put-secret` again with the new value. Every notebook that reads it picks up the new value on its next run, and you edit no code. That alone is a good reason to use scopes.

---

## 5. Service principals: who the job runs as

In lesson 12 you met **service principals**, identities for programs. Use one for production jobs:

| Job runs as… | Problem |
|---|---|
| Priya, the engineer who built it | Priya leaves → that account is disabled → the job fails at 06:00 |
| `sp-foodrun-etl` (service principal) | Nobody's leaving date matters; its grants are exactly what the job needs |

Give the service principal:
- `READ` on the `foodrun` secret scope
- `USE CATALOG`, `USE SCHEMA`, `SELECT` and `MODIFY` on the FoodRun schemas it writes
- `READ FILES` on the landing volume or external location

Then set the job's **Run as** to the service principal. In a bundle (lesson 16), this is a `run_as` block (⚠️ VERIFY the exact key when you deploy).

The CLI and bundles can also **log in as** a service principal (OAuth machine-to-machine) for CI/CD pipelines. Chapter 19 covers that.

---

## 6. Networking in one minute (for later)

You will hear these words in architecture discussions. You don't need them to learn Databricks, so this is just a map:

| Term | One-line meaning |
|---|---|
| **Control plane** | The Databricks-run part: UI, notebooks, job scheduler |
| **Compute plane** | Where clusters run: in your cloud account (classic) or in Databricks' account (serverless) |
| **Customer-managed VPC / VNet injection** | Classic clusters run inside a network you control |
| **Private Link** | Traffic between you and Databricks avoids the public internet |
| **IP access lists** | Only listed IP ranges can open the workspace |

Serverless networking (network connectivity configurations, egress controls) has its own rules (⚠️ VERIFY current names in the docs). Chapter 18 (cloud platform) and Chapter 26 (non-functional requirements) go deeper.

### Try it
1. A teammate's notebook has `password = "foodrun123"` in cell 2 and is in Git. List the steps to fix it properly. (Hint: changing the notebook is not enough. Why?)
2. Write the CLI commands to create a scope `foodrun_api`, store an API token in it without putting the token in your shell history, and let `data_engineers` read it.
3. You run `print(dbutils.secrets.get("foodrun", "pg_user"))` and see `[REDACTED]`. Is the secret now perfectly safe from anyone who can run code in that notebook? Explain.
4. Match each to AWS, Azure or GCP: managed identity, IAM role, service account.

---

## Summary

- Data lives in **your** cloud storage. Databricks reaches it through a **storage credential** (IAM role, managed identity or service account) wrapped by an **external location**. Users never see keys.
- Passwords and tokens go in **secret scopes**. Read them with `dbutils.secrets.get(scope, key)`.
- `[REDACTED]` hides exact values in notebook output only. Real safety comes from **scope ACLs** (`READ`, `WRITE`, `MANAGE`).
- CLI: `create-scope`, `put-secret`, `list-scopes`, `list-secrets`, `put-acl`.
- Production jobs run as a **service principal**.

**Next:** [14: Jobs and workflows](14-jobs-and-workflows.md)

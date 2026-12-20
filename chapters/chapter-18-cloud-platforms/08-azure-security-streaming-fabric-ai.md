# 08: Azure Key Vault, Managed Identities, Event Hubs, Synapse/Fabric, AI Foundry

> The rest of the Azure data track: how workloads authenticate without secrets, how streams arrive, where the warehouse lives, and where AI services plug in.

## What you'll learn
- Entra ID, Azure RBAC, managed identities, Key Vault
- Event Hubs and its Kafka-compatible endpoint
- Synapse and Microsoft Fabric in an Azure platform
- Azure AI Foundry (Azure OpenAI) for data teams

⚠️ NOT RUN: no Azure subscription in this setup; code follows the Azure SDK docs.

---

## 1. Identity: Entra ID + RBAC + managed identities
- **Entra ID** (formerly Azure AD) holds users, groups, **service principals** (app identities) and **managed identities**.
- **Azure RBAC** assigns a role to a principal at a scope (management group > subscription > resource group > resource). Control-plane roles (Owner, Contributor) manage resources; **data-plane** roles (Storage Blob Data Reader, Key Vault Secrets User, Azure Event Hubs Data Sender) access data. A Contributor can't read blobs without a data role (unless keys are enabled, another reason to disable them).
- **Managed identity**: Azure creates and rotates the credential; code gets tokens from the platform. *System-assigned* (lives and dies with one resource) or *user-assigned* (shared by several resources, created separately). ADF, Databricks access connectors, Functions, VMs, AKS workloads (workload identity) all support them.
```python
# ⚠️ NOT RUN. DefaultAzureCredential tries env vars, workload identity, managed identity, Azure CLI login ...
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from azure.storage.blob import BlobServiceClient

cred = DefaultAzureCredential()
db_password = SecretClient("https://kv-foodrun-prod.vault.azure.net", cred).get_secret("orders-db-password").value
blobs = BlobServiceClient("https://foodrunlakeprod.blob.core.windows.net", credential=cred)   # no key, no SAS
```
The same code works on a laptop (Azure CLI login) and in production (managed identity).

## 2. Key Vault
Stores secrets, keys (encryption keys, incl. HSM-backed) and certificates. Use RBAC permission model, soft delete + purge protection, private endpoint, and access via managed identity. ADF linked services reference Key Vault secrets; Databricks has **Key Vault-backed secret scopes** (`dbutils.secrets.get("kv", "orders-db-password")`). Customer-managed keys in Key Vault can encrypt storage accounts and Databricks.

## 3. Event Hubs
Managed event ingestion: **namespace** (throughput units, processing units or capacity units) > **event hub** (≈ Kafka topic) > **partitions**; consumer groups; capture to ADLS as Avro/Parquet. It exposes a **Kafka endpoint**, so the Chapter 13 producers work with config changes only:
```python
# ⚠️ NOT RUN: Chapter 13's confluent-kafka producer pointed at Event Hubs (Standard tier or higher)
conf = {
    "bootstrap.servers": "evhns-foodrun.servicebus.windows.net:9093",
    "security.protocol": "SASL_SSL",
    "sasl.mechanism": "OAUTHBEARER",           # Entra ID; or PLAIN with "$ConnectionString" as username
    # oauth_cb=... token from azure.identity
}
```
Spark Structured Streaming reads it with the Kafka source (Chapter 14). Alternatives: Azure Stream Analytics (SQL on streams), Fabric Eventstreams.

## 4. Synapse and Fabric
Details in Chapter 17 lesson 03. In a typical Azure platform:
- Databricks + Unity Catalog for engineering and ML, with Databricks SQL or **Fabric** (via OneLake shortcuts / mirroring of UC tables ⚠️ VERIFY) for BI in Power BI.
- Or Fabric end to end: Data Factory pipelines → Lakehouse (Spark, Delta in OneLake) → Warehouse → Power BI Direct Lake.
- Synapse dedicated pools in existing estates; new builds usually choose Fabric or Databricks.
- **Microsoft Purview** for catalog, lineage, classification and data governance across these.

## 5. Azure AI Foundry
Microsoft's platform for building AI apps: model catalog (Azure OpenAI GPT models, plus Llama, Mistral and others), deployments with quotas, prompt flow / agents, evaluations, content safety. For data engineers: enrich data (classification, extraction, embeddings) in Databricks or Functions with batch deployments to control cost, store embeddings in AI Search or a vector index, and govern access with managed identities and private endpoints. Chapter 21 goes deeper.

## 6. Interview answer
> "Azure workloads authenticate with managed identities: Azure rotates the credential, and RBAC data-plane roles like Storage Blob Data Contributor grant access, so code uses DefaultAzureCredential and no keys. Remaining secrets live in Key Vault with RBAC, soft delete and purge protection, referenced from ADF linked services and Databricks secret scopes. Streams land in Event Hubs, which speaks the Kafka protocol, so Kafka producers and Spark's Kafka source work unchanged."

---

**Next:** [09: The GCP Track: GCS, Dataproc, Composer, Cloud SQL, BigQuery, Pub/Sub, Dataflow, Vertex AI](09-gcp-track.md)

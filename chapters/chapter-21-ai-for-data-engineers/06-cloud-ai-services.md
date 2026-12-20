# 06: Cloud AI Services: Bedrock, Azure AI Foundry, Vertex AI

> In production you'll call models through your cloud's managed AI service: same IAM, networking, logging and billing as the rest of the platform, and your data stays in your account. This lesson maps the three services and shows the calls. ⚠️ NOT RUN: everything here needs a cloud account with model access; the rest of the chapter runs locally instead.

## What you'll learn
- What Bedrock, Azure AI Foundry and Vertex AI offer
- The calls: chat/generate, embeddings, managed RAG
- Batch inference for data pipelines
- Security, cost and quota concerns for data engineers
- AI functions inside SQL (Databricks, Snowflake, BigQuery)

---

## 1. The three services
| | AWS **Bedrock** | Azure **AI Foundry** (Azure OpenAI) | Google **Vertex AI** |
|---|---|---|---|
| Models | Anthropic Claude, Amazon Nova/Titan, Meta Llama, Mistral, Cohere, others | OpenAI GPT models, plus a catalog (Llama, Mistral, Phi, others) | Gemini, plus Model Garden (Claude, Llama, open models) |
| Chat API | `Converse` / `InvokeModel` | Chat Completions / Responses | `generateContent` |
| Embeddings | Titan Text Embeddings, Cohere Embed | text-embedding-3 models | `text-embedding` / Gemini embedding models |
| Managed RAG | Knowledge Bases (S3 → chunk → embed → OpenSearch/Aurora/pgvector) | "On your data" with Azure AI Search | Vertex AI Search, RAG Engine |
| Agents | Bedrock Agents / AgentCore | Foundry Agent Service | Agent Builder / Agent Engine |
| Guardrails | Bedrock Guardrails | Content Safety, prompt shields | safety settings, Model Armor |
| Batch | Batch inference jobs (S3 in/out) | Batch API (files) | Batch prediction (GCS/BigQuery) |
Model names, regions and features change monthly ⚠️ VERIFY in the console before you design around one.

## 2. Calling a model
```python
# ⚠️ NOT RUN: Amazon Bedrock Converse API (rag.generate_with_llm in the project)
import boto3
br = boto3.client("bedrock-runtime", region_name="ap-south-1")
r = br.converse(modelId="<model id or inference profile>",            # ⚠️ VERIFY ids available in your region
                system=[{"text": "Answer only from the context. Cite sources as [doc#section]."}],
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={"maxTokens": 300, "temperature": 0})
answer = r["output"]["message"]["content"][0]["text"]
usage = r["usage"]                                                     # inputTokens, outputTokens: log these for cost
```
```python
# ⚠️ NOT RUN: Azure OpenAI in AI Foundry, keyless auth with Entra ID
from openai import AzureOpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
client = AzureOpenAI(azure_endpoint="https://<resource>.openai.azure.com", api_version="<ver>",   # ⚠️ VERIFY
    azure_ad_token_provider=get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"))
r = client.chat.completions.create(model="<deployment name>", temperature=0,
                                   messages=[{"role": "system", "content": RULES}, {"role": "user", "content": prompt}])
```
```python
# ⚠️ NOT RUN: Vertex AI with the Google Gen AI SDK
from google import genai
client = genai.Client(vertexai=True, project="foodrun-prod", location="asia-south1")
r = client.models.generate_content(model="<gemini model>", contents=prompt, config={"temperature": 0})
```
Embeddings are the same pattern (`rag.embed_with_bedrock` shows Titan): batch your texts, store `model_id` and dimension with every vector, and retry with backoff on throttling.

## 3. AI in SQL
The warehouse can call models row by row, which is often the simplest pipeline for classification, extraction and summaries over tables:
```sql
-- ⚠️ NOT RUN, syntax ⚠️ VERIFY per platform
-- Databricks
SELECT ticket_id, ai_classify(body, ARRAY('refund', 'late delivery', 'app bug', 'other')) AS topic FROM support.tickets;
SELECT ai_query('<serving endpoint>', CONCAT('Extract the order id from: ', body)) FROM support.tickets;
-- Snowflake Cortex
SELECT SNOWFLAKE.CORTEX.SENTIMENT(review_text), SNOWFLAKE.CORTEX.COMPLETE('<model>', prompt) FROM reviews;
-- BigQuery
SELECT * FROM AI.GENERATE_TABLE(MODEL `foodrun.gemini`, (SELECT body AS prompt FROM support.tickets), STRUCT(...));
```
Treat these like any expensive UDF: run on the incremental slice only, cache results in a table keyed by input hash, cap the rows in dev, and test outputs (allowed labels, valid JSON).

## 4. Batch inference for pipelines
Classifying 2M support tickets is a **batch** job, not 2M synchronous calls: write prompts as JSONL to S3/Blob/GCS, submit a batch job (usually ~50% cheaper ⚠️ VERIFY, results within hours), load the outputs, validate, MERGE into the target. Same idempotency rules as Ch 12: key every request by an id so a rerun doesn't double-bill or duplicate rows.

## 5. What data engineers own
| Concern | Do |
|---|---|
| **Data residency and privacy** | use the region your data must stay in; check the provider doesn't train on your data (managed services generally don't by default ⚠️ VERIFY terms); scrub PII before prompts |
| **Network** | private endpoints / VPC endpoints (PrivateLink, Private Endpoint, Private Service Connect); no public egress from the data VPC |
| **Identity** | IAM roles / managed identities, not API keys in code; least privilege per model |
| **Quotas** | tokens-per-minute and requests-per-minute limits; provisioned throughput for steady load; exponential backoff with jitter |
| **Cost** | log input/output tokens per call with a `use_case` tag; budgets and alerts; cache repeated prompts (prompt caching where supported) |
| **Observability** | log prompt version, model id, chunk ids, latency, tokens, answer, user feedback; sample for human review; mask PII in logs |
| **Evaluation** | the golden set from lesson 04 runs on every prompt/model change before deploy |

## Check yourself
1. Name each cloud's managed RAG service and the vector store it uses.
2. Why is classifying 2M tickets a batch job, and how do you make it idempotent?
3. List four things you log for every model call.
4. How do you keep model traffic off the public internet?

---

**Next:** [07: Using AI Assistants for SQL and PySpark](07-ai-assistants-for-sql-and-pyspark.md)

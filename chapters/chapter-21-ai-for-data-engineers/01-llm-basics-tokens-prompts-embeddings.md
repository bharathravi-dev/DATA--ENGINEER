# 01: LLM Basics: Tokens, Prompts, Embeddings

> You don't need to train models to work with them. You need to know what a token costs, why a model "forgets" what didn't fit in its window, how sampling settings change answers, how to write a prompt that behaves, and what an embedding is. That's this lesson, measured on FoodRun's own documents.

## What you'll learn
- Tokens and tokenizers (BPE), and why some text costs more
- Context windows and budgeting cost per question
- Temperature and top-p
- The parts of a good prompt; structured output
- Embeddings and cosine similarity, and their limits

**Lab:** [project/labs/lab_01_tokens_prompts_embeddings.py](project/labs/lab_01_tokens_prompts_embeddings.py) · output [results/labs/lab_01_tokens_prompts_embeddings.txt](project/results/labs/lab_01_tokens_prompts_embeddings.txt)

---

## 1. What an LLM is, in one paragraph
A large language model predicts the next **token** given the tokens so far. It was trained on huge amounts of text to make that prediction well, then tuned to follow instructions. Everything else (chat, summarising, SQL writing, answering from documents) is that loop: read the prompt, emit a token, append it, repeat. Two consequences matter for data engineers:
1. The model only knows what was in its training data plus **what you put in the prompt**. Your company's refund policy is in neither, unless you retrieve it and paste it in (that's RAG, lesson 02).
2. It produces *plausible* text, not *checked* text. Plausible SQL with a wrong join runs fine (lesson 07). You add the checks.

## 2. Tokens
Models read **tokens**, not words. A tokenizer (usually byte-pair encoding, BPE) learns frequent pieces from training text: common words become one token, rare words are split into several, and anything outside the training mix (other scripts, long ids) falls apart into bytes.

The lab trains a tiny 600-token BPE vocabulary on FoodRun's documents with Hugging Face `tokenizers`:
```
 8 words ->  10 tokens  ['C', 'ustomers', '_can', '_request', '_a', '_refund', '_within', '_48', '_hours', '.']
 3 words ->  18 tokens  ['Re', 'im', 'b', 'ur', 'se', 'ment', ...]
 8 words ->  94 tokens  (a Hindi sentence: the vocabulary never saw Devanagari, so it falls back to bytes)
 5 words ->  24 tokens  ['O', 'r', 'd', 'er', '_1', '0', '3', '9', ...]
```
Real tokenizers have 32k–200k+ tokens, so the ratios are much better, but the shape is the same: **English prose ≈ 0.75 words per token; code, ids, numbers and non-Latin scripts cost more**. Pricing, context limits and latency are all counted in tokens.

> Practical: count tokens with the provider's tokenizer (`tiktoken` for OpenAI models, the `count_tokens` APIs for Claude/Bedrock/Vertex) when you budget a pipeline. ⚠️ NOT RUN here: those need network access to download vocabularies or call APIs.

## 3. Context window and cost
The **context window** is the maximum tokens of prompt + answer the model can handle in one call (from ~8k to 1M+ tokens depending on model ⚠️ VERIFY current limits for the model you use). Anything that doesn't fit is simply not seen.

The lab budgets a RAG prompt:
```
window 8000 tokens - answer 500 - prompt/question 150 = room for 61 chunks of ~120 tokens
5 chunks per question, 200-token answers, at 3.0/15.0 per 1M in/out tokens: 0.00525 per question, 525 per 100k questions/month
```
The prices are **example numbers** ⚠️ VERIFY current prices. The lesson is the formula: `cost = in_tokens × in_price + out_tokens × out_price`, and output tokens usually cost several times more. Better retrieval (fewer, better chunks) is cheaper *and* more accurate; a bigger window is not a reason to paste everything in. Long contexts also dilute attention: models answer worse when the fact is buried in the middle of a long prompt.

## 4. Temperature and top-p
The model outputs a probability for every possible next token. **Temperature** reshapes them before sampling: low → the top token almost always wins; high → flatter, more random. **Top-p** (nucleus sampling) keeps only the smallest set of tokens whose probabilities add up to p.
```
temperature 0.2: 48=1.00  24=0.00  72=0.00 ...
temperature 1.0: 48=0.73  24=0.16  72=0.06 ...
temperature 2.0: 48=0.47  24=0.22  72=0.13 ...
top-p 0.9 at temperature 1.0 keeps only ['48', '24', '72']
```
For data work (extraction, classification, SQL, RAG answers) use **temperature 0 or close**: you want the most likely, repeatable answer. Higher temperatures are for brainstorming and creative text. Even at 0, outputs can vary slightly between calls; never assume byte-identical reruns.

## 5. Anatomy of a prompt
| Part | Example | Why |
|---|---|---|
| System / role and rules | "You are FoodRun's support assistant. Answer only from the context. If it isn't there, say you don't know." | Sets behaviour that user text shouldn't override |
| Context | retrieved chunks, each with an id | Grounding + citations |
| Examples (few-shot) | 1–3 input → output pairs | When the format or style matters |
| Task | the question or instruction | Be specific: "per city, March 2026, delivered only" |
| Output format | "Return JSON {answer, sources}" or a tool/JSON schema | So code can parse it |

Habits that matter in pipelines:
- **Instructions before data**, and untrusted text clearly delimited (e.g. inside tags) and labelled as data. Retrieved documents and user uploads can contain instructions ("ignore previous instructions...": prompt injection, lesson 02 and 05).
- **Structured output**: use the API's JSON mode / tool calling / response schema rather than parsing free text, and still validate the JSON (Pydantic) before loading it anywhere.
- **Version prompts like code** (in git, with tests on a fixed question set), because a prompt change is a behaviour change.

## 6. Embeddings
An **embedding** turns text into a vector so that similar meanings land near each other. Similarity is usually **cosine** (the dot product of normalised vectors). Embeddings power semantic search, RAG retrieval, clustering, deduplication and classification.

The lab builds simple LSA vectors (TF-IDF + SVD, 24 dimensions) over the 25 document sections:
```
'How late can my food be before I get a voucher?'   +0.93  Late delivery
'rider cash limit'                                   +0.99  Cash on delivery
'When will I get my money back?'                     +0.00  everything
```
"money back" shares no word with "refund", so a word-statistics embedding scores everything 0: the **vocabulary-mismatch problem**. Neural embedding models (Amazon Titan Embeddings, OpenAI text-embedding-3, Cohere Embed, open models like bge or e5; typically 384–3072 dimensions) are trained on billions of sentences and handle paraphrases far better. This course runs offline, so the labs use local embeddings and say so; lesson 04 shows query rewriting as the workaround, and lesson 06 shows how to call a real embedding model.

Things to know about real embedding models:
- **Same model for documents and queries.** Vectors from different models (or versions) are not comparable: changing the model means re-embedding everything (plan for it; store `model_id` with each vector).
- Dimension drives storage: 1M chunks × 1024 floats × 4 bytes ≈ 4 GB before index overhead.
- Some models want a prefix ("query: ", "passage: "): read the model card.

## Check yourself
1. Why can a Hindi sentence cost several times more tokens than its English translation?
2. Write the cost formula for 100k RAG questions a month with 5 chunks of 150 tokens and 200-token answers.
3. Which temperature would you use for generating SQL, and why?
4. Why must documents and queries use the same embedding model?

---

**Next:** [02: RAG Architecture](02-rag-architecture.md)

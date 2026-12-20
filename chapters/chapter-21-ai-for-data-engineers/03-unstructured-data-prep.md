# 03: Data Engineering for AI: Preparing Unstructured Data

> Garbage in, confident garbage out. Most RAG quality problems are parsing and cleaning problems: headers in the middle of sentences, tables flattened into word soup, an old policy version indexed next to the new one. This lesson turns FoodRun's PDFs into clean, governed chunks.

## What you'll learn
- What PDF extraction actually returns, and how to clean it
- Recovering structure: headings, paragraphs, tables
- PII scrubbing, versioning, access metadata
- Handing off chunks as JSONL with content hashes
- Doing this at scale on Spark/Databricks

**Lab:** [project/labs/lab_02_unstructured_data_prep.py](project/labs/lab_02_unstructured_data_prep.py) · output [results/labs/lab_02_unstructured_data_prep.txt](project/results/labs/lab_02_unstructured_data_prep.txt)

---

## 1. The corpus
[corpus.py](project/corpus.py) holds six FoodRun documents (refund policy v2 and a superseded v1, the delivery partner SOP, restaurant onboarding, the data retention standard, and a restricted finance close runbook). `make_pdfs()` renders them with `reportlab` as small multi-page PDFs **with running headers, footers, page numbers and a table**, because that's what real documents look like.

## 2. Raw extraction
`pypdf` gives you text per page, line by line as laid out:
```
| FoodRun Internal | Delivery Partner Operating Procedure | v3 (2026-01-15)
| Confidential: internal    Page 2
| Cash on delivery
| Partners may carry at most Rs 5,000 in cash. Above
| that limit the app blocks new cash orders until the
```
Headers land mid-document, every visual line ends in a newline, words can be hyphenated across lines. Embedding this as-is pollutes every chunk with "Confidential: internal Page 2".

## 3. Clean and recover structure
[rag.py](project/rag.py) `clean()` and `sections()`:
1. Drop lines matching the header/footer patterns (`HEADER`, `FOOTER` regexes). 20 of 149 lines here.
2. Detect headings with a layout heuristic (short, capitalised, no final period, follows the end of a paragraph).
3. Re-join paragraph lines with spaces; fix hyphenation.
4. **Measure it**: the lab checks every recovered section against the source text: 6 of 6 documents exact. Layout heuristics break silently when a template changes, so keep a few known documents as a regression test (that's `test_pdf_round_trip_recovers_every_section`).

Better tools when the layout is harder:
| Tool | Notes |
|---|---|
| `pdfplumber`, `pymupdf` | coordinates, fonts and tables; good heading detection from font size |
| `unstructured`, Docling | element types (Title, NarrativeText, Table) out of the box |
| AWS Textract, Azure AI Document Intelligence, Google Document AI | managed OCR + layout + tables for scans and forms |
| Databricks `ai_parse_document` ⚠️ VERIFY | SQL function that parses documents in the lakehouse |
| OCR (Tesseract) | scanned images; check quality, it's often the weakest link |

## 4. Tables
The onboarding guide's commission table comes out as `Tier Commission Period New 12% first 90 days Standard 18% after 90 days`. The facts are there, but the row/column relationship is gone, so "what's the commission period for Standard?" becomes a guess. Extract tables separately and store them as Markdown rows (`| Standard | 18% | after 90 days |`) or, for big tables, load them into a real table and answer with SQL (lesson 07) instead of RAG.

## 5. Govern before you index
| Concern | Do this | Lab |
|---|---|---|
| **PII** | scrub emails and phones with regexes; names need NER (Presidio, spaCy, Amazon Comprehend, Azure AI Language) | the finance runbook's contact becomes `[EMAIL] or [PHONE]` |
| **Versions** | index only the current version; keep `version`, `valid_from`, `status` in metadata | v1 refund policy (24 hours) dropped |
| **Access** | carry the source system's ACL or an `audience` label onto every chunk | `public` / `internal` / `restricted` |
| **Untrusted content** | scan user/partner uploads for injection patterns; keep them in a separate index | mini project quarantines `menu-upload-117` |
| **Lineage** | `doc_id`, `section`, `source_uri`, `ingested_at`, `parser_version`, `embedding_model` | Ch 20 lineage applies to vectors too |
| **Erasure** | a deleted source document or a GDPR request must delete its chunks and vectors | Ch 20 lesson 07 |

## 6. The hand-off: JSONL with hashes
The lab writes `work/chunks.jsonl`, one chunk per line with `id`, `doc_id`, `section`, `text`, metadata and a `hash` of the text. The hash is what makes ingestion incremental: next run, only chunks whose hash changed are re-embedded, and ids that vanished are deleted (mini project). Embedding calls cost money and time; re-embedding 1M unchanged chunks every night is a classic waste.

## 7. At scale
The same steps on Spark/Databricks:
```python
# ⚠️ NOT RUN: sketch for Databricks
raw = spark.read.format("binaryFile").load("s3://foodrun-docs/policies/*.pdf")      # path, content, modificationTime
parsed = raw.withColumn("doc", parse_pdf_udf("content"))                           # pandas UDF wrapping your parser
chunks = parsed.select("path", F.explode(chunk_udf("doc")).alias("c")).select("path", "c.*")
chunks = chunks.withColumn("hash", F.sha2("text", 256))
(chunks.write.format("delta").mode("overwrite").saveAsTable("ai.policy_chunks"))  # MERGE on (id, hash) for incremental
```
Use Auto Loader for new files, a Delta table with Change Data Feed as the source of the vector index (Databricks Vector Search syncs from it; lesson 05), and the Ch 20 quality checks on chunk counts, empty texts and duplicate hashes.

## Check yourself
1. Name three things that go wrong if you embed raw `pypdf` output.
2. How would you detect that a parser change broke heading detection before it reaches production?
3. Why does every chunk need an `audience` (or ACL) field?
4. What does the content hash buy you?

---

**Next:** [04: Chunking and Retrieval Evaluation](04-chunking-and-retrieval-evaluation.md)

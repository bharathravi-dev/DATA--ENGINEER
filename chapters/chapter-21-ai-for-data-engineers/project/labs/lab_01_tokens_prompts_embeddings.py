"""Lab 01: LLM basics without an LLM: train a BPE tokenizer and count tokens, see what temperature and top-p do
to next-token sampling, anatomy of a prompt, and embeddings + cosine similarity."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
from tokenizers import Tokenizer, models, pre_tokenizers, trainers  # noqa: E402

import corpus  # noqa: E402
import rag  # noqa: E402
from common import title  # noqa: E402

title("1. tokens: train a small BPE tokenizer on FoodRun's documents")
texts = [f"{h}. {t}" for d in corpus.DOCS for h, t in d["sections"]] * 20
tok = Tokenizer(models.BPE(unk_token="[UNK]"))
tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
tok.train_from_iterator(texts, trainers.BpeTrainer(vocab_size=600, special_tokens=["[UNK]"], show_progress=False,
                                                   initial_alphabet=pre_tokenizers.ByteLevel.alphabet()))
print(f"  vocabulary size {tok.get_vocab_size()} (real LLM tokenizers: ~32k to 200k+)")
for s in ["Customers can request a refund within 48 hours.",
          "Contactless delivery photos are deleted after 30 days.",
          "Reimbursement eligibility notwithstanding",                 # rare words split into many pieces
          "ग्राहक 48 घंटे में रिफंड मांग सकते हैं",                     # Hindi: bytes the tokenizer never saw
          "Order 1039906 costs Rs 1,388.99"]:
    enc = tok.encode(s)
    pieces = [p.replace("Ġ", "_") for p in enc.tokens]
    print(f"  {len(s.split()):2d} words -> {len(enc.ids):3d} tokens  {pieces[:12]}{' ...' if len(pieces) > 12 else ''}")
print("  Common words in the training text become one token; rare words, numbers and other scripts cost many.")
print("  That's why the same text in Hindi or with long ids can cost several times more tokens in a real model.")

title("2. context window and cost: budget a RAG prompt")
ctx_window, answer_budget = 8000, 500
system_and_question = 150
chunk_tokens = 120
k = (ctx_window - answer_budget - system_and_question) // chunk_tokens
print(f"  window {ctx_window} tokens - answer {answer_budget} - prompt/question {system_and_question} = room for {k} chunks of ~{chunk_tokens} tokens")
in_price, out_price = 3.0, 15.0     # example prices per million tokens, ⚠️ VERIFY your model's real prices
per_q = (system_and_question + 5 * chunk_tokens) * in_price / 1e6 + 200 * out_price / 1e6
print(f"  5 chunks per question, 200-token answers, at {in_price}/{out_price} per 1M in/out tokens: "
      f"{per_q:.5f} per question, {per_q * 100_000:,.0f} per 100k questions/month")
print("  Retrieval quality decides how few chunks you need; fewer, better chunks are cheaper and more accurate.")

title("3. temperature and top-p: how the next token is sampled")
cands = ["48", "24", "72", "within", "seven"]
logits = np.array([4.0, 2.5, 1.5, 1.0, 0.2])
for temp in (0.2, 1.0, 2.0):
    p = np.exp(logits / temp) / np.exp(logits / temp).sum()
    print(f"  temperature {temp}: " + "  ".join(f"{c}={x:.2f}" for c, x in zip(cands, p)))
p = np.exp(logits) / np.exp(logits).sum()
order = np.argsort(-p)
keep = order[: np.searchsorted(np.cumsum(p[order]), 0.9) + 1]
print(f"  top-p 0.9 at temperature 1.0 keeps only {[cands[i] for i in keep]}; the rest can never be sampled")
print("  For extraction, SQL generation and RAG answers use temperature 0 (or low): you want the most likely answer.")

title("4. anatomy of a prompt")
print("""  [system]      role and rules: "You are FoodRun's support assistant. Answer only from the context."
  [context]     retrieved chunks with ids, so the answer can cite them
  [examples]    1-3 worked examples of input -> desired output (few-shot), when format matters
  [task]        the question / the instruction
  [format]      "Return JSON: {"answer": str, "sources": [str]}"; or use the API's structured output / tool schema
  Put instructions before the data, delimit untrusted text clearly, and never let retrieved text override rules.""")

title("5. embeddings: text -> vector; similar meaning -> nearby vectors")
chunks = [f"{h}. {t}" for d in corpus.DOCS if d["id"] != "refund-policy-v1" for h, t in d["sections"]]
emb = rag.LsaEmbedder(dims=24).fit(chunks)
qs = ["When will I get my money back?", "How late can my food be before I get a voucher?", "rider cash limit"]
heads = [c.split(".")[0] for c in chunks]
for q in qs:
    sims = emb.embed(chunks) @ emb.embed([q])[0]
    top = np.argsort(-sims)[:3]
    print(f"  '{q}'")
    for i in top:
        print(f"      {sims[i]:+.2f}  {heads[i]}")
print("  'money back' shares no word with any document, so every score is 0: the vocabulary-mismatch problem.")
print("  Cosine similarity = dot product of normalised vectors. These LSA vectors (24 dims, fit on 25 sections) only")
print("  know word co-occurrence in this corpus; neural embedding models (Titan, OpenAI, Cohere, bge, e5; 384-3072")
print("  dims) are trained on billions of sentences and match paraphrases like 'money back' = 'refund' far better.")

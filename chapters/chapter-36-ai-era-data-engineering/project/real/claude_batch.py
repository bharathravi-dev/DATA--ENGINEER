"""NOT RUN here. Label reviews with the Message Batches API: asynchronous, 50% of standard price,
results usually within an hour (up to 24 h). Good for nightly backfills, not for live traffic."""
import json
import sys
import time
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_pipeline import ReviewLabel, build_prompt  # noqa: E402
from common import make_reviews  # noqa: E402

MODEL = "claude-opus-5-5"
SCHEMA = ReviewLabel.model_json_schema()
SCHEMA["additionalProperties"] = False

client = anthropic.Anthropic()
reviews = make_reviews(500)
batch = client.messages.batches.create(requests=[
    {"custom_id": r["review_id"],                       # your key to join results back
     "params": {"model": MODEL, "max_tokens": 1024,
                "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
                "messages": [{"role": "user", "content": build_prompt(r["text"])}]}}
    for r in reviews])
print("batch", batch.id)

while client.messages.batches.retrieve(batch.id).processing_status != "ended":
    time.sleep(60)

ok, failed = 0, []
for item in client.messages.batches.results(batch.id):
    if item.result.type == "succeeded" and item.result.message.stop_reason != "refusal":
        text = next(b.text for b in item.result.message.content if b.type == "text")
        ReviewLabel.model_validate(json.loads(text))   # still validate: trust, but check
        ok += 1
    else:
        failed.append(item.custom_id)                   # errored / expired / refused -> retry or dead-letter
print(f"succeeded={ok} to_retry={len(failed)}")

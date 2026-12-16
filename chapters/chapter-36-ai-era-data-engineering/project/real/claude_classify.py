"""NOT RUN here. Lab 02's review labelling against the real Claude API.

Needs: pip install anthropic pydantic ; sign in with `ant auth login` or set ANTHROPIC_API_KEY.
"""
import asyncio
import sys
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_pipeline import PROMPT_TEMPLATE, ReviewLabel, cache_key  # noqa: E402
from common import CATEGORIES, cost_usd  # noqa: E402

MODEL = "claude-opus-5-5"
client = anthropic.AsyncAnthropic(max_retries=5)       # SDK retries 429/5xx with backoff for you


async def label(text: str, sem: asyncio.Semaphore) -> tuple[ReviewLabel | None, int, int]:
    prompt = PROMPT_TEMPLATE.format(version="v1", categories=", ".join(CATEGORIES), text=text)
    async with sem:
        msg = await client.beta.messages.parse(
            model=MODEL,
            max_tokens=1024,
            output_config={"effort": "low"},            # simple classification: low effort is enough
            messages=[{"role": "user", "content": prompt}],
            output_format=ReviewLabel,                  # structured outputs: response matches the schema
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",                        # if the model declines, the API retries a fallback model
        )
    if msg.stop_reason == "refusal":                    # always check before reading content
        return None, msg.usage.input_tokens, msg.usage.output_tokens
    return msg.parsed_output, msg.usage.input_tokens, msg.usage.output_tokens


async def main(texts: list[str]):
    sem = asyncio.Semaphore(8)                          # stay inside your rate limit
    unique = list(dict.fromkeys(texts))                 # dedupe before paying (add a persistent cache in production)
    results = await asyncio.gather(*(label(t, sem) for t in unique))
    itok = sum(r[1] for r in results)
    otok = sum(r[2] for r in results)
    for t, (lb, _, _) in zip(unique, results):
        print(cache_key(t, MODEL, "v1")[:8], lb.model_dump() if lb else "REFUSED -> dead-letter queue")
    print(f"tokens in={itok} out={otok} cost=${cost_usd(MODEL, itok, otok):.4f}")


if __name__ == "__main__":
    asyncio.run(main(["Order came 50 minutes late and the biryani was cold. I want a refund.",
                      "Loved the masala dosa, hot and fresh. Will order again!"]))

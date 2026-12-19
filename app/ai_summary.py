"""Optional: a short written cost summary for a buyer, generated with Claude.

Runs only if ANTHROPIC_API_KEY is set. Everything else in the app works without it.
The model only gets the numbers we calculated, so it explains them rather than inventing data.
"""

import json
import os

import anthropic

MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = (
    "You are a cost engineer at a car manufacturer. You get a should-cost breakdown for a "
    "purchased part and a 6-month material price forecast. Write a short briefing for a buyer "
    "preparing a supplier negotiation: the main cost drivers, how the expected material price "
    "changes affect the part price, and one or two concrete negotiation points. Use only the "
    "numbers provided. At most 120 words, plain text, no headings."
)


def is_enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def summarize(breakdown: dict, forecast: dict) -> str:
    client = anthropic.Anthropic()
    # If the model declines a request, the API retries it on a fallback model automatically.
    response = client.beta.messages.create(
        model=MODEL,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        max_tokens=2000,
        output_config={"effort": "low"},
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": json.dumps({"cost_breakdown": breakdown, "forecast": forecast}, indent=2),
            }
        ],
    )
    if response.stop_reason == "refusal":
        return "The AI summary is not available for this request."
    return "".join(block.text for block in response.content if block.type == "text").strip()

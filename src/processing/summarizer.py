"""
Uses Claude to produce a plain-English summary of a regulatory bulletin.
Kept separate from classification (classifier.py) so each prompt stays focused
and easy to evaluate/iterate on independently.
"""
import os
import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

MODEL = "claude-sonnet-4-6"

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are a regulatory analyst assistant supporting a finance and \
compliance team at a multinational company. Given the title and text of a \
regulatory bulletin, write a concise, plain-English summary for a busy \
finance/compliance audience.

Rules:
- 3-4 sentences maximum.
- Lead with what changed or was announced.
- Include any stated effective date or compliance deadline if mentioned.
- Do not add speculation beyond what the source text supports.
- Write for someone who has not read the original bulletin.
"""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def summarize(title: str, raw_text: str) -> str:
    message = client.messages.create(
        model=MODEL,
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Title: {title}\n\nBulletin text:\n{raw_text}",
            }
        ],
    )
    return message.content[0].text.strip()

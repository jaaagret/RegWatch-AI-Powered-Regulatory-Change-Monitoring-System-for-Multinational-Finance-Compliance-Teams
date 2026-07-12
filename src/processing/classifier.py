"""
Uses Claude to classify a regulatory bulletin: regulatory domain, likely
affected business units, urgency level, and any compliance deadline.

Returns structured JSON so it can be stored and filtered on in the database
and dashboard.
"""
import os
import json
import yaml
import anthropic
from pathlib import Path
from tenacity import retry, stop_after_attempt, wait_exponential

MODEL = "claude-sonnet-4-6"

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "sources.yaml"


def _load_config() -> dict:
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def _build_system_prompt(config: dict) -> str:
    domains = list(config["business_unit_mapping"].keys())
    urgency_levels = config["urgency_levels"]
    urgency_desc = "\n".join(f"- {k}: {v}" for k, v in urgency_levels.items())

    return f"""You are a regulatory classification assistant for a multinational \
company's finance and compliance team. Given a regulatory bulletin, classify it \
and respond with ONLY a valid JSON object (no markdown fences, no preamble).

The JSON object must have exactly these keys:
- "domain": one of {domains}
- "urgency": one of {list(urgency_levels.keys())}
- "urgency_reason": one sentence explaining the urgency assignment
- "compliance_deadline": a date string (YYYY-MM-DD) if one is stated or clearly \
implied in the text, otherwise an empty string

Urgency guidance:
{urgency_desc}

Respond with ONLY the JSON object.
"""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def classify(title: str, raw_text: str) -> dict:
    config = _load_config()
    system_prompt = _build_system_prompt(config)

    message = client.messages.create(
        model=MODEL,
        max_tokens=300,
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": f"Title: {title}\n\nBulletin text:\n{raw_text}",
            }
        ],
    )

    text = message.content[0].text.strip()
    # Defensive cleanup in case the model wraps the JSON in fences anyway
    text = text.replace("```json", "").replace("```", "").strip()

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        # Fail safe: default to a conservative classification rather than crash
        result = {
            "domain": "other",
            "urgency": "Medium",
            "urgency_reason": "Could not parse model output; defaulted for review.",
            "compliance_deadline": "",
        }

    # Attach business units based on the configured mapping
    mapping = config["business_unit_mapping"]
    result["business_units"] = mapping.get(result.get("domain", "other"), ["Compliance"])

    return result

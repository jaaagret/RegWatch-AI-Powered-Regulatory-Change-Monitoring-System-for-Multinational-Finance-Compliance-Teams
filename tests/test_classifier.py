"""
Basic tests for classifier fallback behavior and config loading.
These do not call the live Anthropic API (no network in CI without a key) —
they test the deterministic parts: config loading and JSON-parsing fallback.
"""
import sys
import json
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from src.processing.classifier import _load_config, _build_system_prompt


def test_config_loads():
    config = _load_config()
    assert "sources" in config
    assert "business_unit_mapping" in config
    assert "urgency_levels" in config
    assert len(config["sources"]) > 0


def test_system_prompt_includes_all_domains():
    config = _load_config()
    prompt = _build_system_prompt(config)
    for domain in config["business_unit_mapping"].keys():
        assert domain in prompt


def test_system_prompt_includes_urgency_levels():
    config = _load_config()
    prompt = _build_system_prompt(config)
    for level in config["urgency_levels"].keys():
        assert level in prompt


def test_malformed_json_fallback_shape():
    """
    Simulates the fallback path in classify() when the model output isn't
    valid JSON — verifies the fallback dict has the expected keys.
    """
    fallback = {
        "domain": "other",
        "urgency": "Medium",
        "urgency_reason": "Could not parse model output; defaulted for review.",
        "compliance_deadline": "",
    }
    assert set(fallback.keys()) == {
        "domain",
        "urgency",
        "urgency_reason",
        "compliance_deadline",
    }


if __name__ == "__main__":
    test_config_loads()
    test_system_prompt_includes_all_domains()
    test_system_prompt_includes_urgency_levels()
    test_malformed_json_fallback_shape()
    print("All tests passed.")

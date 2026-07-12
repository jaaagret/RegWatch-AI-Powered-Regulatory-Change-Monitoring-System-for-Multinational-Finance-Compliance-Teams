"""
RegWatch pipeline orchestrator.

Usage:
    python src/main.py            # fetch live RSS feeds, process, store, alert
    python src/main.py --demo     # process bundled sample data instead of live feeds
"""
import sys
import json
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Allow running as `python src/main.py` from repo root
sys.path.append(str(Path(__file__).resolve().parents[1]))

from src.ingestion.fetch_sources import fetch_new_items
from src.processing.summarizer import summarize
from src.processing.classifier import classify
from src.storage.database import (
    init_db,
    already_seen,
    content_hash,
    insert_regulation,
    get_unalerted_by_urgency,
    mark_alerted,
)
from src.alerts.notifier import alert

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("regwatch")

SAMPLE_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_regulations.json"


def load_demo_items() -> list[dict]:
    with open(SAMPLE_DATA_PATH, "r") as f:
        raw_items = json.load(f)

    new_items = []
    for item in raw_items:
        h = content_hash(item["source_name"], item["title"], item.get("link", ""))
        if already_seen(h):
            continue
        new_items.append(item)
    return new_items


def process_item(item: dict) -> dict:
    """Runs summarization + classification for a single raw item."""
    summary = summarize(item["title"], item["raw_text"])
    classification = classify(item["title"], item["raw_text"])

    return {
        **item,
        "summary": summary,
        "domain": classification["domain"],
        "business_units": classification["business_units"],
        "urgency": classification["urgency"],
        "urgency_reason": classification["urgency_reason"],
        "compliance_deadline": classification["compliance_deadline"],
    }


def run(demo: bool = False):
    init_db()

    items = load_demo_items() if demo else fetch_new_items()
    logger.info(f"Processing {len(items)} new item(s) [demo={demo}]")

    for raw_item in items:
        try:
            processed = process_item(raw_item)
            regulation_id = insert_regulation(processed)
            logger.info(
                f"Stored '{processed['title'][:60]}...' "
                f"[{processed['urgency']}] (id={regulation_id})"
            )
        except Exception as e:
            logger.error(f"Failed to process item '{raw_item.get('title')}': {e}")

    # Fire alerts for anything High/Critical that hasn't been alerted yet
    to_alert = get_unalerted_by_urgency(("Critical", "High"))
    logger.info(f"Sending {len(to_alert)} alert(s) for High/Critical items")
    for item in to_alert:
        item["business_units"] = item["business_units"].split(",")
        alert(item)
        mark_alerted(item["id"])

    logger.info("Pipeline run complete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RegWatch pipeline")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use bundled sample data instead of fetching live RSS feeds",
    )
    args = parser.parse_args()
    run(demo=args.demo)

"""
Ingestion: pulls new bulletins from regulator RSS feeds defined in
config/sources.yaml, filters out anything already stored in the database.
"""
import feedparser
import yaml
import logging
from pathlib import Path

from src.storage.database import already_seen, content_hash

logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "sources.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def fetch_new_items() -> list[dict]:
    """
    Fetches all configured RSS sources and returns only entries not already
    seen in the database (by content hash of source+title+link).
    """
    config = load_config()
    new_items = []

    for source in config["sources"]:
        try:
            feed = feedparser.parse(source["url"])
        except Exception as e:
            logger.warning(f"Failed to fetch {source['name']}: {e}")
            continue

        for entry in feed.entries:
            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()
            if not title:
                continue

            h = content_hash(source["name"], title, link)
            if already_seen(h):
                continue

            new_items.append(
                {
                    "source_name": source["name"],
                    "jurisdiction": source["jurisdiction"],
                    "title": title,
                    "link": link,
                    "published_at": entry.get("published", ""),
                    "raw_text": entry.get("summary", title),
                }
            )

    logger.info(f"Fetched {len(new_items)} new regulatory items")
    return new_items


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    items = fetch_new_items()
    for i in items:
        print(f"[{i['jurisdiction']}] {i['source_name']}: {i['title']}")

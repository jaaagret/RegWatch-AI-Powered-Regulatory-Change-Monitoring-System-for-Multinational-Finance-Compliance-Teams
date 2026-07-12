"""
SQLite storage layer for RegWatch.

Swap this module out for a Postgres/Snowflake client in production —
the rest of the pipeline only depends on the functions defined here.
"""
import sqlite3
import hashlib
import os
from contextlib import contextmanager
from datetime import datetime, timezone

DB_PATH = os.environ.get("DATABASE_PATH", "data/regwatch.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS regulations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash    TEXT UNIQUE NOT NULL,
    source_name     TEXT NOT NULL,
    jurisdiction    TEXT NOT NULL,
    title           TEXT NOT NULL,
    link            TEXT,
    published_at    TEXT,
    raw_text        TEXT,
    summary         TEXT,
    domain          TEXT,
    business_units  TEXT,        -- JSON-encoded list
    urgency         TEXT,
    urgency_reason  TEXT,
    compliance_deadline TEXT,
    alerted         INTEGER DEFAULT 0,
    ingested_at     TEXT NOT NULL
);
"""


def content_hash(source_name: str, title: str, link: str) -> str:
    """Stable hash used to dedupe bulletins across pipeline runs."""
    raw = f"{source_name}|{title}|{link}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@contextmanager
def get_connection():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.execute(SCHEMA)


def already_seen(hash_value: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM regulations WHERE content_hash = ?", (hash_value,)
        ).fetchone()
        return row is not None


def insert_regulation(item: dict) -> int:
    """
    item keys expected: source_name, jurisdiction, title, link, published_at,
    raw_text, summary, domain, business_units (list), urgency, urgency_reason,
    compliance_deadline
    """
    h = content_hash(item["source_name"], item["title"], item.get("link", ""))
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO regulations (
                content_hash, source_name, jurisdiction, title, link,
                published_at, raw_text, summary, domain, business_units,
                urgency, urgency_reason, compliance_deadline, ingested_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                h,
                item["source_name"],
                item["jurisdiction"],
                item["title"],
                item.get("link", ""),
                item.get("published_at", ""),
                item.get("raw_text", ""),
                item.get("summary", ""),
                item.get("domain", "other"),
                ",".join(item.get("business_units", [])),
                item.get("urgency", "Medium"),
                item.get("urgency_reason", ""),
                item.get("compliance_deadline", ""),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        return cur.lastrowid


def mark_alerted(regulation_id: int):
    with get_connection() as conn:
        conn.execute(
            "UPDATE regulations SET alerted = 1 WHERE id = ?", (regulation_id,)
        )


def get_unalerted_by_urgency(urgencies=("Critical", "High")):
    placeholders = ",".join("?" for _ in urgencies)
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM regulations
            WHERE alerted = 0 AND urgency IN ({placeholders})
            ORDER BY ingested_at DESC
            """,
            urgencies,
        ).fetchall()
        return [dict(r) for r in rows]


def get_all(limit: int = 500):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM regulations ORDER BY ingested_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

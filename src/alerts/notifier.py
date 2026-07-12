"""
Sends alerts for High/Critical regulatory items via Slack webhook and/or email.
Both are optional — if the relevant env vars aren't set, that channel is skipped.
"""
import os
import smtplib
import logging
import requests
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)

SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")
SMTP_HOST = os.environ.get("SMTP_HOST")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")
ALERT_EMAIL_TO = os.environ.get("ALERT_EMAIL_TO")


def _format_message(item: dict) -> str:
    return (
        f"*[{item['urgency']}] {item['title']}*\n"
        f"Jurisdiction: {item['jurisdiction']} | Domain: {item['domain']}\n"
        f"Affected units: {item['business_units']}\n"
        f"Deadline: {item.get('compliance_deadline') or 'Not specified'}\n"
        f"{item['summary']}\n"
        f"Link: {item.get('link', 'N/A')}"
    )


def send_slack_alert(item: dict) -> bool:
    if not SLACK_WEBHOOK_URL:
        logger.info("SLACK_WEBHOOK_URL not set — skipping Slack alert")
        return False
    try:
        resp = requests.post(
            SLACK_WEBHOOK_URL, json={"text": _format_message(item)}, timeout=10
        )
        resp.raise_for_status()
        return True
    except Exception as e:
        logger.warning(f"Slack alert failed: {e}")
        return False


def send_email_alert(item: dict) -> bool:
    if not (SMTP_HOST and SMTP_USER and SMTP_PASSWORD and ALERT_EMAIL_TO):
        logger.info("SMTP settings incomplete — skipping email alert")
        return False
    try:
        msg = MIMEText(_format_message(item))
        msg["Subject"] = f"[RegWatch:{item['urgency']}] {item['title']}"
        msg["From"] = SMTP_USER
        msg["To"] = ALERT_EMAIL_TO

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as e:
        logger.warning(f"Email alert failed: {e}")
        return False


def alert(item: dict):
    """Fires all configured alert channels for a single regulatory item."""
    sent_slack = send_slack_alert(item)
    sent_email = send_email_alert(item)
    if not sent_slack and not sent_email:
        logger.info(
            f"No alert channel configured — item '{item['title']}' logged only."
        )

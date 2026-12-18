"""Lead notifications: Telegram bot and/or email (SMTP), configured via env vars.

All settings are optional. If nothing is configured, notifications are skipped
(lead is still saved and logged). Sending runs in a background task so the
form response is never delayed by a slow third-party API.
"""

import asyncio
import logging
import os
import smtplib
import urllib.parse
import urllib.request
from email.message import EmailMessage

logger = logging.getLogger("uvicorn.error")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
NOTIFY_EMAIL_TO = os.getenv("NOTIFY_EMAIL_TO", "")


def _format_message(lead: dict) -> str:
    budget = lead.get("budget") or "не указан"
    return (
        "🆕 Новая заявка с сайта\n\n"
        f"Имя: {lead['name']}\n"
        f"Контакт: {lead['contact']}\n"
        f"Бюджет: {budget}\n\n"
        f"Задача:\n{lead['description']}"
    )


def _send_telegram(lead: dict) -> bool:
    """Send via Telegram Bot API. Returns True on success."""
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        return False
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode(
        {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": _format_message(lead),
            "parse_mode": "HTML",
        }
    ).encode()
    try:
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            ok = resp.status == 200
        if ok:
            logger.info("Telegram notification sent for lead #%s", lead["id"])
        return ok
    except Exception:
        logger.exception("Telegram notification failed for lead #%s", lead["id"])
        return False


def _send_email(lead: dict) -> bool:
    """Send via SMTP. Port 465 = implicit SSL, 587 = STARTTLS. Returns True on success."""
    if not (SMTP_HOST and NOTIFY_EMAIL_TO):
        return False
    msg = EmailMessage()
    msg["Subject"] = f"Заявка с сайта: {lead['name']} (#{lead['id']})"
    msg["From"] = SMTP_USER or "portfolio@localhost"
    msg["To"] = NOTIFY_EMAIL_TO
    msg.set_content(_format_message(lead))
    try:
        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as server:
                if SMTP_USER:
                    server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
                server.ehlo()
                if SMTP_USER:
                    server.starttls()
                    server.ehlo()
                    server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
        logger.info("Email notification sent for lead #%s", lead["id"])
        return True
    except Exception:
        logger.exception("Email notification failed for lead #%s", lead["id"])
        return False


async def notify_new_lead(lead: dict) -> None:
    """Entry point for BackgroundTasks: try all configured channels."""
    sent = False
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        sent = await asyncio.to_thread(_send_telegram, lead) or sent
    if SMTP_HOST and NOTIFY_EMAIL_TO:
        sent = await asyncio.to_thread(_send_email, lead) or sent
    if not sent:
        logger.info(
            "No notification channels configured (or all failed) for lead #%s — skipped",
            lead["id"],
        )
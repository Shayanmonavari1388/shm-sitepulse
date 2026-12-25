"""Alerts: Telegram and email notifications when a site is down or its
SSL certificate is about to expire.

Credentials come only from environment variables, never from the config
file, so a sites config can be committed to git safely:

Telegram:
    SITEPULSE_TELEGRAM_BOT_TOKEN   bot token from @BotFather
    SITEPULSE_TELEGRAM_CHAT_ID     chat/channel id the bot posts to

Email (SMTP):
    SITEPULSE_SMTP_HOST            e.g. smtp.gmail.com
    SITEPULSE_SMTP_PORT            default 587
    SITEPULSE_SMTP_USER            login user (optional)
    SITEPULSE_SMTP_PASSWORD        login password / app password (optional)
    SITEPULSE_SMTP_FROM            sender address (default: SMTP user)
    SITEPULSE_SMTP_TO              recipient(s), comma-separated
    SITEPULSE_SMTP_TLS             "1" (default) for STARTTLS, "0" to skip

Secrets are never included in error messages or printed output.
"""

from __future__ import annotations

import json
import os
import smtplib
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.message import EmailMessage

from .checks.http_check import HttpResult
from .checks.ssl_check import SslResult
from .i18n import t

DEFAULT_SSL_WARN_DAYS = 14


class AlertError(Exception):
    """Alert configuration or delivery problem (message is secret-free)."""


@dataclass(frozen=True)
class Alert:
    label: str
    url: str
    kind: str  # "down" | "head_mismatch" | "ssl_expiring" | "ssl_error"
    detail: str = ""


def collect_alerts(
    results: list[tuple[str, HttpResult, SslResult | None]],
    ssl_warn_days: int = DEFAULT_SSL_WARN_DAYS,
) -> list[Alert]:
    """Turn check results into alerts: down sites, HEAD/GET mismatch,
    SSL expiring within ``ssl_warn_days`` and broken SSL."""
    alerts: list[Alert] = []
    for label, http, ssl_result in results:
        if http.error:
            alerts.append(Alert(label, http.url, "down", http.error))
        elif not http.ok:
            alerts.append(Alert(label, http.url, "down", f"HTTP {http.status_code}"))
        elif http.head_mismatch:
            alerts.append(
                Alert(label, http.url, "head_mismatch",
                      f"GET {http.status_code} / HEAD {http.head_status}")
            )
        if ssl_result is not None and ssl_result.error not in (None, "not-https"):
            alerts.append(Alert(label, http.url, "ssl_error", ssl_result.error))
        elif (
            ssl_result is not None
            and ssl_result.days_left is not None
            and ssl_result.days_left <= ssl_warn_days
        ):
            alerts.append(
                Alert(label, http.url, "ssl_expiring", str(ssl_result.days_left))
            )
    return alerts


def format_alert_message(alerts: list[Alert], lang: str = "fa") -> str:
    lines = [f"🚨 {t(lang, 'alert_title')} ({len(alerts)})"]
    for alert in alerts:
        if alert.kind == "down":
            what = f"{t(lang, 'alert_down')}: {alert.detail}"
        elif alert.kind == "head_mismatch":
            what = f"{t(lang, 'alert_head_mismatch')} ({alert.detail})"
        elif alert.kind == "ssl_expiring":
            what = f"{t(lang, 'alert_ssl_expiring')}: {alert.detail} {t(lang, 'ssl_days_left')}"
        elif alert.kind == "ssl_error":
            what = f"{t(lang, 'alert_ssl_error')}: {alert.detail}"
        else:  # pragma: no cover - defensive
            what = alert.kind
        lines.append(f"• {alert.label} — {what}\n  {alert.url}")
    lines.append(t(lang, "alert_footer"))
    return "\n".join(lines)


# --- Telegram ---------------------------------------------------------------


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str
    chat_id: str


def telegram_config_from_env(env: dict | None = None) -> TelegramConfig:
    env = os.environ if env is None else env
    token = (env.get("SITEPULSE_TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (env.get("SITEPULSE_TELEGRAM_CHAT_ID") or "").strip()
    missing = [
        name
        for name, value in (
            ("SITEPULSE_TELEGRAM_BOT_TOKEN", token),
            ("SITEPULSE_TELEGRAM_CHAT_ID", chat_id),
        )
        if not value
    ]
    if missing:
        raise AlertError("missing environment variable(s): " + ", ".join(missing))
    return TelegramConfig(bot_token=token, chat_id=chat_id)


def send_telegram(
    message: str,
    config: TelegramConfig,
    timeout: float = 20.0,
    opener=None,
) -> None:
    """Send ``message`` via the Telegram Bot API. Raises AlertError."""
    url = f"https://api.telegram.org/bot{config.bot_token}/sendMessage"
    payload = json.dumps(
        {"chat_id": config.chat_id, "text": message, "disable_web_page_preview": True}
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Never include the URL: it contains the bot token.
        raise AlertError(f"Telegram API returned HTTP {exc.code}") from None
    except Exception as exc:
        raise AlertError(f"Telegram send failed: {type(exc).__name__}") from None
    if not body.get("ok"):
        raise AlertError(f"Telegram API error: {body.get('description', 'unknown')}")


# --- Email (SMTP) -----------------------------------------------------------


@dataclass(frozen=True)
class EmailConfig:
    host: str
    port: int
    sender: str
    recipients: tuple[str, ...]
    user: str = ""
    password: str = ""
    use_tls: bool = True


def email_config_from_env(env: dict | None = None) -> EmailConfig:
    env = os.environ if env is None else env
    host = (env.get("SITEPULSE_SMTP_HOST") or "").strip()
    recipients = tuple(
        part.strip()
        for part in (env.get("SITEPULSE_SMTP_TO") or "").split(",")
        if part.strip()
    )
    user = (env.get("SITEPULSE_SMTP_USER") or "").strip()
    sender = (env.get("SITEPULSE_SMTP_FROM") or "").strip() or user
    missing = []
    if not host:
        missing.append("SITEPULSE_SMTP_HOST")
    if not recipients:
        missing.append("SITEPULSE_SMTP_TO")
    if not sender:
        missing.append("SITEPULSE_SMTP_FROM (or SITEPULSE_SMTP_USER)")
    if missing:
        raise AlertError("missing environment variable(s): " + ", ".join(missing))
    try:
        port = int(env.get("SITEPULSE_SMTP_PORT") or 587)
    except ValueError:
        raise AlertError("SITEPULSE_SMTP_PORT must be a number") from None
    return EmailConfig(
        host=host,
        port=port,
        sender=sender,
        recipients=recipients,
        user=user,
        password=env.get("SITEPULSE_SMTP_PASSWORD") or "",
        use_tls=(env.get("SITEPULSE_SMTP_TLS") or "1").strip() != "0",
    )


def send_email(
    subject: str,
    message: str,
    config: EmailConfig,
    timeout: float = 30.0,
    smtp_factory=None,
) -> None:
    """Send ``message`` over SMTP (STARTTLS by default). Raises AlertError."""
    mail = EmailMessage()
    mail["Subject"] = subject
    mail["From"] = config.sender
    mail["To"] = ", ".join(config.recipients)
    mail.set_content(message)
    factory = smtp_factory or smtplib.SMTP
    try:
        with factory(config.host, config.port, timeout=timeout) as smtp:
            if config.use_tls:
                smtp.starttls()
            if config.user:
                smtp.login(config.user, config.password)
            smtp.send_message(mail)
    except Exception as exc:
        raise AlertError(f"SMTP send failed: {type(exc).__name__}: {exc}") from None


# --- Dispatch ----------------------------------------------------------------


def dispatch_alerts(
    alerts: list[Alert],
    lang: str = "fa",
    telegram: bool = False,
    email: bool = False,
    env: dict | None = None,
    telegram_sender=send_telegram,
    email_sender=send_email,
) -> list[dict]:
    """Send the alert message to every requested channel.

    Returns one ``{"channel", "ok", "error"}`` dict per requested channel;
    a failing channel does not stop the others. With no alerts nothing
    is sent and the result is empty.
    """
    if not alerts or not (telegram or email):
        return []
    message = format_alert_message(alerts, lang=lang)
    subject = f"🚨 {t(lang, 'alert_title')} ({len(alerts)})"
    results: list[dict] = []
    if telegram:
        try:
            telegram_sender(message, telegram_config_from_env(env))
            results.append({"channel": "telegram", "ok": True, "error": None})
        except AlertError as exc:
            results.append({"channel": "telegram", "ok": False, "error": str(exc)})
    if email:
        try:
            email_sender(subject, message, email_config_from_env(env))
            results.append({"channel": "email", "ok": True, "error": None})
        except AlertError as exc:
            results.append({"channel": "email", "ok": False, "error": str(exc)})
    return results

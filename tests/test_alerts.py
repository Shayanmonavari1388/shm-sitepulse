"""Tests for Telegram/email alerts (down site, SSL expiry, delivery)."""

import io
import json
import os
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from sitepulse.alerts import (
    AlertError,
    EmailConfig,
    TelegramConfig,
    collect_alerts,
    dispatch_alerts,
    email_config_from_env,
    format_alert_message,
    send_email,
    send_telegram,
    telegram_config_from_env,
)
from sitepulse.checks.http_check import HttpResult
from sitepulse.checks.ssl_check import SslResult
from sitepulse.cli import main


def _result(label="a", ok=True, status=200, head=200, ssl_days=90,
            error=None, ssl_error=None):
    http = HttpResult(url=f"https://{label}.example", ok=ok, status_code=status,
                      head_status=head, response_ms=100.0, error=error)
    ssl_result = SslResult(host=f"{label}.example", ok=ssl_days > 0,
                           days_left=ssl_days, error=ssl_error)
    return label, http, ssl_result


class CollectAlertsTests(unittest.TestCase):
    def test_healthy_site_no_alerts(self):
        self.assertEqual(collect_alerts([_result()]), [])

    def test_down_error_and_bad_status(self):
        alerts = collect_alerts([
            _result("a", ok=False, error="URLError: refused"),
            _result("b", ok=False, status=503, head=503),
        ])
        self.assertEqual([a.kind for a in alerts], ["down", "down"])
        self.assertIn("503", alerts[1].detail)

    def test_head_mismatch_alert(self):
        alerts = collect_alerts([_result(status=200, head=404)])
        self.assertEqual([a.kind for a in alerts], ["head_mismatch"])

    def test_ssl_expiring_threshold(self):
        self.assertEqual(collect_alerts([_result(ssl_days=15)]), [])
        alerts = collect_alerts([_result(ssl_days=14)])
        self.assertEqual(alerts[0].kind, "ssl_expiring")
        self.assertEqual(alerts[0].detail, "14")
        self.assertEqual(collect_alerts([_result(ssl_days=20)], ssl_warn_days=30)[0].kind,
                         "ssl_expiring")

    def test_ssl_error_but_not_plain_http(self):
        alerts = collect_alerts([_result(ssl_error="SSLError: expired")])
        self.assertEqual([a.kind for a in alerts], ["ssl_error"])
        self.assertEqual(collect_alerts([_result(ssl_error="not-https")]), [])

    def test_format_message_fa_en(self):
        alerts = collect_alerts([_result("shop", ok=False, status=500, head=500,
                                          ssl_days=3)])
        fa = format_alert_message(alerts, lang="fa")
        en = format_alert_message(alerts, lang="en")
        self.assertIn("هشدار SitePulse (2)", fa)
        self.assertIn("سایت پایین است", fa)
        self.assertIn("SSL نزدیک انقضاست: 3 روز تا انقضا", fa)
        self.assertIn("SitePulse alert (2)", en)
        self.assertIn("site is down", en)


class TelegramTests(unittest.TestCase):
    def test_config_from_env_and_missing(self):
        cfg = telegram_config_from_env(
            {"SITEPULSE_TELEGRAM_BOT_TOKEN": "tok", "SITEPULSE_TELEGRAM_CHAT_ID": "42"})
        self.assertEqual(cfg.chat_id, "42")
        with self.assertRaises(AlertError) as ctx:
            telegram_config_from_env({})
        self.assertIn("SITEPULSE_TELEGRAM_BOT_TOKEN", str(ctx.exception))

    def test_send_success_payload(self):
        captured = {}

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({"ok": True, "result": {}}).encode()

        def fake_opener(request, timeout=None):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode())
            return FakeResponse()

        send_telegram("hello", TelegramConfig("SECRETTOK", "42"), opener=fake_opener)
        self.assertIn("/botSECRETTOK/sendMessage", captured["url"])
        self.assertEqual(captured["payload"]["chat_id"], "42")
        self.assertEqual(captured["payload"]["text"], "hello")

    def test_send_failure_never_leaks_token(self):
        def failing_opener(request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, None)

        with self.assertRaises(AlertError) as ctx:
            send_telegram("x", TelegramConfig("SECRETTOK", "42"), opener=failing_opener)
        self.assertIn("401", str(ctx.exception))
        self.assertNotIn("SECRETTOK", str(ctx.exception))

    def test_send_api_not_ok(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({"ok": False, "description": "chat not found"}).encode()

        with self.assertRaises(AlertError) as ctx:
            send_telegram("x", TelegramConfig("t", "42"),
                          opener=lambda req, timeout=None: FakeResponse())
        self.assertIn("chat not found", str(ctx.exception))


class FakeSMTP:
    instances = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port
        self.tls = False
        self.login_args = None
        self.sent = None
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self):
        self.tls = True

    def login(self, user, password):
        self.login_args = (user, password)

    def send_message(self, mail):
        self.sent = mail


class EmailTests(unittest.TestCase):
    def setUp(self):
        FakeSMTP.instances = []

    def test_config_from_env(self):
        cfg = email_config_from_env({
            "SITEPULSE_SMTP_HOST": "smtp.example.com",
            "SITEPULSE_SMTP_USER": "me@example.com",
            "SITEPULSE_SMTP_PASSWORD": "pw",
            "SITEPULSE_SMTP_TO": "a@example.com, b@example.com",
        })
        self.assertEqual(cfg.port, 587)
        self.assertEqual(cfg.sender, "me@example.com")
        self.assertEqual(cfg.recipients, ("a@example.com", "b@example.com"))
        self.assertTrue(cfg.use_tls)
        with self.assertRaises(AlertError):
            email_config_from_env({"SITEPULSE_SMTP_HOST": "h"})
        with self.assertRaises(AlertError):
            email_config_from_env({
                "SITEPULSE_SMTP_HOST": "h", "SITEPULSE_SMTP_TO": "a@b.c",
                "SITEPULSE_SMTP_FROM": "f@b.c", "SITEPULSE_SMTP_PORT": "abc"})

    def test_send_email_tls_login_and_content(self):
        cfg = EmailConfig(host="smtp.example.com", port=587,
                          sender="me@example.com",
                          recipients=("a@example.com",),
                          user="me@example.com", password="pw")
        send_email("Subject", "Body text", cfg, smtp_factory=FakeSMTP)
        smtp = FakeSMTP.instances[0]
        self.assertTrue(smtp.tls)
        self.assertEqual(smtp.login_args, ("me@example.com", "pw"))
        self.assertEqual(smtp.sent["Subject"], "Subject")
        self.assertIn("Body text", smtp.sent.get_content())

    def test_send_email_failure(self):
        def broken_factory(host, port, timeout=None):
            raise OSError("connection refused")

        cfg = EmailConfig(host="h", port=25, sender="f@b.c",
                          recipients=("a@b.c",), use_tls=False)
        with self.assertRaises(AlertError) as ctx:
            send_email("s", "b", cfg, smtp_factory=broken_factory)
        self.assertIn("SMTP send failed", str(ctx.exception))


class DispatchTests(unittest.TestCase):
    ENV = {
        "SITEPULSE_TELEGRAM_BOT_TOKEN": "tok",
        "SITEPULSE_TELEGRAM_CHAT_ID": "42",
        "SITEPULSE_SMTP_HOST": "smtp.example.com",
        "SITEPULSE_SMTP_FROM": "me@example.com",
        "SITEPULSE_SMTP_TO": "a@example.com",
    }

    def test_no_alerts_sends_nothing(self):
        calls = []
        result = dispatch_alerts([], telegram=True, email=True, env=self.ENV,
                                 telegram_sender=lambda *a: calls.append(a),
                                 email_sender=lambda *a: calls.append(a))
        self.assertEqual(result, [])
        self.assertEqual(calls, [])

    def test_both_channels_and_failure_isolation(self):
        alerts = collect_alerts([_result(ok=False, status=500, head=500)])
        sent = {}

        def ok_telegram(message, config):
            sent["telegram"] = message

        def bad_email(subject, message, config):
            raise AlertError("SMTP send failed: OSError")

        result = dispatch_alerts(alerts, lang="en", telegram=True, email=True,
                                 env=self.ENV, telegram_sender=ok_telegram,
                                 email_sender=bad_email)
        self.assertEqual(result[0], {"channel": "telegram", "ok": True, "error": None})
        self.assertFalse(result[1]["ok"])
        self.assertIn("site is down", sent["telegram"])


class AlertCliTests(unittest.TestCase):
    def test_alert_test_requires_channel(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["alert-test"]), 2)

    def test_alert_test_missing_env_exit_2(self):
        err = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), redirect_stderr(err):
            code = main(["alert-test", "--alert-telegram"])
        self.assertEqual(code, 2)
        self.assertIn("SITEPULSE_TELEGRAM_BOT_TOKEN", err.getvalue())

    def test_alert_test_telegram_success(self):
        env = {"SITEPULSE_TELEGRAM_BOT_TOKEN": "tok",
               "SITEPULSE_TELEGRAM_CHAT_ID": "42"}
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch("sitepulse.cli.send_telegram") as sender, \
                redirect_stdout(out):
            code = main(["alert-test", "--alert-telegram", "--lang", "en"])
        self.assertEqual(code, 0)
        sender.assert_called_once()
        self.assertIn("telegram", out.getvalue())

    def test_check_alert_misconfigured_fails_fast(self):
        err = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), redirect_stderr(err):
            code = main(["check", "https://example.com", "--alert-email", "--no-save"])
        self.assertEqual(code, 2)
        self.assertIn("SITEPULSE_SMTP_HOST", err.getvalue())


if __name__ == "__main__":
    unittest.main()

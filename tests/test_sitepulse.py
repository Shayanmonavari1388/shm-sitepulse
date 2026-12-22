"""Tests with a local HTTP server (no external network)."""

import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from sitepulse.checks.http_check import check_http, score_security_headers
from sitepulse.checks.ssl_check import check_ssl, parse_cert_date
from sitepulse.db import Database
from sitepulse.i18n import is_rtl, t
from sitepulse.report import format_report

SECURITY = {
    "Strict-Transport-Security": "max-age=31536000",
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=()",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence
        pass

    def _send(self, body: bytes, content_type: str = "text/html"):
        self.send_response(200)
        for key, value in SECURITY.items():
            self.send_header(key, value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)

    def do_GET(self):
        if self.path == "/robots.txt":
            self._send(b"User-agent: *\nDisallow:\n", "text/plain")
        elif self.path == "/sitemap.xml":
            self._send(b'<?xml version="1.0"?><urlset></urlset>', "application/xml")
        else:
            self._send(b"<html>ok</html>")

    def do_HEAD(self):
        # Simulate the real-world bug: HEAD 404 while GET is 200.
        if self.path == "/broken-head":
            self.send_response(404)
            self.end_headers()
        else:
            self._send(b"")


class SitePulseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_http_check_ok(self):
        result = check_http(self.base + "/")
        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.head_status, 200)
        self.assertFalse(result.head_mismatch)
        self.assertTrue(result.robots_ok)
        self.assertTrue(result.sitemap_ok)
        self.assertIsNotNone(result.response_ms)

    def test_head_mismatch_detected(self):
        result = check_http(self.base + "/broken-head")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.head_status, 404)
        self.assertTrue(result.head_mismatch)

    def test_security_score_full_via_csp_frame_ancestors(self):
        score, missing = score_security_headers(SECURITY)
        self.assertEqual(score, 100)
        self.assertEqual(missing, [])

    def test_security_score_missing(self):
        score, missing = score_security_headers({"X-Content-Type-Options": "nosniff"})
        self.assertLess(score, 100)
        self.assertIn("Strict-Transport-Security", missing)

    def test_ssl_not_https(self):
        result = check_ssl(self.base + "/")
        self.assertEqual(result.error, "not-https")
        self.assertFalse(result.ok)

    def test_parse_cert_date(self):
        dt = parse_cert_date("Feb 23 12:00:00 2027 GMT")
        self.assertEqual((dt.year, dt.month, dt.day), (2027, 2, 23))

    def test_db_roundtrip_and_history(self):
        with TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test.db")
            http = check_http(self.base + "/")
            db.save_check(http, check_ssl(self.base + "/"))
            rows = db.history(self.base + "/")
            db.close()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["status_code"], 200)
            self.assertEqual(rows[0]["security_score"], 100)

    def test_i18n_rtl_and_report(self):
        self.assertTrue(is_rtl("fa"))
        self.assertFalse(is_rtl("en"))
        self.assertIn("سلامت", t("fa", "title"))
        http = check_http(self.base + "/")
        report_fa = format_report(http, check_ssl(self.base + "/"), lang="fa")
        report_en = format_report(http, None, lang="en")
        self.assertIn("گزارش سلامت سایت", report_fa)
        self.assertIn("Site health report", report_en)


if __name__ == "__main__":
    unittest.main()
